"""Modern yerel masaüstü pencere sunucusu (`pywebview` Edge WebView2 + çerçevesiz `--app` yedeği)."""
from __future__ import annotations

import ctypes
import json
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from dataclasses import dataclass, field
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from . import ai_ecosystem, bootstrap, claude_setup, evren_api, history_backup, keystore, panel_status, platform_auth, updates
from . import platform_info as pi
from .platform_info import PlatformInfo, no_window_flags, resource_path


@dataclass
class JobState:
    id: str
    status: str = "running"  # "running" | "done" | "error"
    percent: int = 0
    stage: str = "Hazırlanıyor..."
    logs: list[str] = field(default_factory=list)
    error: str | None = None
    result: dict[str, Any] = field(default_factory=dict)


def _parameter_size(model: dict, prefix: str = "") -> int | None:
    pattern = rf"(?:^|[-_/]){prefix}(\d{{1,5}}(?:\.\d{{1,4}})?)b(?=$|[-_/])"
    for label in (model.get("source_model") or "", model["id"]):
        match = re.search(pattern, label, re.IGNORECASE)
        if match:
            return int(Decimal(match[1]) * 1_000_000_000)
    return None


def _serialize_models(raw_models: list[dict]) -> list[dict]:
    usable = evren_api.usable_models(raw_models)
    out = []
    for m in usable:
        declared_parameters = m.get("parameter_count")
        parameters = declared_parameters or _parameter_size(m)
        out.append({
            "id": m["id"],
            "raw": m,
            "context_length": m.get("context_length"),
            "default_max_output_tokens": m.get("default_max_output_tokens"),
            "parameter_count": parameters,
            "parameters_from_name": bool(parameters and not declared_parameters),
            "active_parameters_from_name": _parameter_size(m, "a"),
            "capabilities": m.get("capabilities") or {},
            "modalities": m.get("modalities") or [],
            "pricing": m.get("pricing") or {},
            "metadata": {key: m.get(key) for key in ("source_model", "precision", "architecture", "owned_by", "license")},
            "peak_active": evren_api.peak_active(m),
            "peak_multiplier": ((m.get("pricing") or {}).get("peak") or {}).get("multiplier"),
        })
    return out


class EvrenUiServer:
    def __init__(self, info: PlatformInfo) -> None:
        self.info = info
        self.updater = updates.AutomaticUpdater(info)
        self.token = secrets.token_urlsafe(32)
        self.ui_dir = resource_path("ui")
        self.assets_dir = resource_path("assets")
        self._lock = threading.Lock()
        self._jobs: dict[str, JobState] = {}
        self._models_cache: list[dict] = []
        self._ecosystem_cache: ai_ecosystem.SkillSyncReport | None = None
        self._pending_key: str | None = None
        self._key_auth_lock = threading.Lock()
        self._key_auth_retry_at = 0.0
        self._workdir: Path = claude_setup.default_workdir(info)
        self._webview_window: Any = None
        self._last_heartbeat: float = time.monotonic()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._prefs: dict[str, Any] = self._read_prefs()
        self.port: int = 0

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def launch_url(self) -> str:
        return f"{self.base_url}/?t={urllib.parse.quote(self.token, safe='')}"

    def attach_webview_window(self, win: Any) -> None:
        self._webview_window = win

    # ---------- Kalıcı Arayüz Tercihleri ----------
    # Arayüz her açılışta rastgele bir yerel portta servis edildiği için
    # tarayıcı deposu (localStorage) oturumlar arasında korunmaz. Bu yüzden
    # oturum izni gibi seçimler kullanıcının ayar klasöründeki JSON dosyasında
    # tutulur ve arayüze /api/state üzerinden geri verilir.

    def _prefs_path(self) -> Path:
        return self.info.config_dir / "ui_prefs.json"

    def _read_prefs(self) -> dict[str, Any]:
        try:
            raw = json.loads(self._prefs_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        mode = raw.get("permission_mode")
        if not isinstance(mode, str) or mode not in claude_setup.PERMISSION_MODES:
            mode = "manual"
        remember = raw.get("remember_permission")
        if not isinstance(remember, bool):
            remember = True
        return {"permission_mode": mode, "remember_permission": remember}

    def _write_prefs(self) -> bool:
        path = self._prefs_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(json.dumps(self._prefs, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            return False
        return True

    def start(self) -> None:
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt: str, *args: Any) -> None:
                return

            def _send_json(self, code: int, data: dict) -> None:
                raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(raw)

            def _send_bytes(self, code: int, raw: bytes, ctype: str) -> None:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(raw)

            def _check_token(self) -> bool:
                got = self.headers.get("X-Evren-Token", "")
                return self._token_matches(got)

            def _token_matches(self, candidate: str) -> bool:
                return bool(candidate) and secrets.compare_digest(candidate.encode("utf-8"), server_ref.token.encode("ascii"))

            def do_GET(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                route = parsed.path

                if route == "/":
                    qs = urllib.parse.parse_qs(parsed.query)
                    q_tok = (qs.get("t") or [""])[0]
                    if not self._token_matches(q_tok):
                        self._send_bytes(HTTPStatus.FORBIDDEN, b"Yetkisiz yerel oturum.", "text/plain; charset=utf-8")
                        return
                    html_path = server_ref.ui_dir / "index.html"
                    html = html_path.read_text(encoding="utf-8")
                    injected = html.replace("__EVREN_SESSION_TOKEN__", server_ref.token)
                    self._send_bytes(HTTPStatus.OK, injected.encode("utf-8"), "text/html; charset=utf-8")
                    return

                if route in ("/style.css", "/app.js"):
                    fpath = (server_ref.ui_dir / route.lstrip("/")).resolve()
                    if not fpath.is_file() or not fpath.is_relative_to(server_ref.ui_dir.resolve()):
                        self._send_bytes(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
                        return
                    ctype = "text/css; charset=utf-8" if route.endswith(".css") else "application/javascript; charset=utf-8"
                    self._send_bytes(HTTPStatus.OK, fpath.read_bytes(), ctype)
                    return

                if route.startswith("/assets/"):
                    rel = route[len("/assets/"):]
                    fpath = (server_ref.assets_dir / rel).resolve()
                    if not fpath.is_file() or not fpath.is_relative_to(server_ref.assets_dir.resolve()):
                        self._send_bytes(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
                        return
                    ctype = mimetypes.guess_type(fpath.name)[0] or "application/octet-stream"
                    self._send_bytes(HTTPStatus.OK, fpath.read_bytes(), ctype)
                    return

                if route.startswith("/api/"):
                    if not self._check_token():
                        self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                        return
                    server_ref._last_heartbeat = time.monotonic()
                    if route == "/api/state":
                        quick = "quick" in urllib.parse.parse_qs(parsed.query)
                        self._send_json(HTTPStatus.OK, server_ref.build_state(load_models=not quick))
                        return
                    if route == "/api/models":
                        key = keystore.read_key(server_ref.info)
                        if key and server_ref._load_models(key):
                            self._send_json(HTTPStatus.OK, {"status": "ok", "models": server_ref._public_models()})
                        else:
                            self._send_json(HTTPStatus.OK, {"status": "error", "message": "EVREN model listesi alınamadı."})
                        return
                    if route == "/api/update-info":
                        self._send_json(HTTPStatus.OK, server_ref.updater.status)
                        return
                    if route.startswith("/api/job/"):
                        jid = route[len("/api/job/"):]
                        job = server_ref.get_job(jid)
                        if not job:
                            self._send_json(HTTPStatus.NOT_FOUND, {"error": "job_not_found"})
                            return
                        self._send_json(HTTPStatus.OK, job)
                        return
                    if route == "/api/ping":
                        self._send_json(HTTPStatus.OK, {"ok": True})
                        return

                self._send_bytes(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

            def do_POST(self) -> None:
                parsed = urllib.parse.urlsplit(self.path)
                route = parsed.path
                if not route.startswith("/api/") or not self._check_token():
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                    return
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    self.close_connection = True
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_length"})
                    return
                if not 0 <= length <= 65536:
                    self.close_connection = True
                    self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "invalid_length"})
                    return
                if length and self.headers.get_content_type() != "application/json":
                    self.close_connection = True
                    self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "json_required"})
                    return
                server_ref._last_heartbeat = time.monotonic()
                raw = self.rfile.read(length) if length > 0 else b"{}"
                try:
                    payload = json.loads(raw.decode("utf-8")) if raw else {}
                except (ValueError, RecursionError):
                    payload = None
                if not isinstance(payload, dict):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                    return

                try:
                    code, resp = server_ref.handle_post(route, payload)
                except Exception:
                    code, resp = 500, {"status": "error", "message": "İşlem tamamlanamadı."}
                self._send_json(code, resp)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = int(self._httpd.server_address[1])
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    # ---------- İş & Durum Yönetimi ----------

    def _public_models(self) -> list[dict]:
        return [{k: v for k, v in m.items() if k != "raw"} for m in self._models_cache]

    def _ecosystem_dict(self, force_sync: bool = False) -> dict:
        if force_sync or self._ecosystem_cache is None:
            if force_sync:
                self._ecosystem_cache = ai_ecosystem.sync_skills(self.info)
            else:
                # Yalnız mevcut durumu hızlı oku (yazma yapmadan)
                claude_skills_dir = ai_ecosystem.claude_skill_dir(self.info)
                existing = (
                    sorted(p.name for p in claude_skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
                    if claude_skills_dir.is_dir()
                    else []
                )
                roots = [r for r in ai_ecosystem.candidate_skill_roots(self.info) if r.is_dir()]
                self._ecosystem_cache = ai_ecosystem.SkillSyncReport(
                    shared_hub=ai_ecosystem.shared_skill_dir(self.info),
                    claude_skill_dir=claude_skills_dir,
                    discovered_roots=roots,
                    imported_skills=[],
                    all_claude_skills=existing,
                    distributed_to=[],
                )
        rep = self._ecosystem_cache
        clis = ai_ecosystem.detect_ai_clis(self.info)
        return {
            "shared_hub": str(rep.shared_hub),
            "total_skills": len(rep.all_claude_skills),
            "imported_count": len(rep.imported_skills),
            "skills": ai_ecosystem.skill_catalog(rep),
            "discovered_roots": [str(r) for r in rep.discovered_roots],
            "clis": [
                {"id": c.id, "name": c.name, "installed": c.installed, "path": str(c.path) if c.path else None}
                for c in clis
            ],
        }

    def _load_models(self, key: str) -> bool:
        if self._models_cache:
            return True
        result = evren_api.list_models(key)
        if result.ok:
            self._models_cache = _serialize_models(result.data.get("data") or [])
        return result.ok

    def build_state(self, load_models: bool = True) -> dict:
        claude_bin = pi.find_claude(self.info)
        has_settings = (self.info.config_dir / "settings.json").is_file()
        key = keystore.read_key(self.info)
        has_key = bool(key)

        if key and load_models:
            self._load_models(key)

        ready = bool(claude_bin and has_key)
        tools = bootstrap.detect_dev_tools(self.info)
        return {
            "os_key": self.info.key,
            "app_version": updates.installed_version(),
            "os_label": self.info.label,
            "system_build": self.info.system_build,
            "arch": self.info.native_arch,
            "is_64bit_os": self.info.is_64bit_os,
            "claude_installed": claude_bin is not None,
            "claude_version": claude_setup.installed_claude_version(self.info, claude_bin),
            "claude_path": str(claude_bin) if claude_bin else None,
            "has_settings": has_settings,
            "has_key": has_key,
            "ready": ready,
            "desktop_window": self._webview_window is not None,
            "workdir": str(self._workdir),
            "prefs": dict(self._prefs),
            "models": self._public_models(),
            "ecosystem": self._ecosystem_dict(force_sync=False),
            "dev_tools": [
                {"id": t.id, "label": t.label, "installed": t.installed, "version": t.version, "winget_id": t.winget_id}
                for t in tools
            ],
        }

    def _spawn_job(self, worker: Callable[[Callable[[str], None], Callable[[int, str], None]], dict]) -> str:
        jid = secrets.token_hex(8)
        job = JobState(id=jid)
        with self._lock:
            self._jobs[jid] = job

        def log(msg: str) -> None:
            with self._lock:
                job.logs.append(msg)

        def progress(pct: int, stage: str) -> None:
            with self._lock:
                job.percent = max(0, min(100, int(pct)))
                job.stage = stage

        def runner() -> None:
            try:
                res = worker(log, progress)
                with self._lock:
                    job.result = res or {}
                    job.percent = 100
                    job.status = "done"
            except Exception as exc:
                with self._lock:
                    job.error = str(exc)
                    job.status = "error"

        threading.Thread(target=runner, daemon=True).start()
        return jid

    def get_job(self, jid: str) -> dict | None:
        with self._lock:
            j = self._jobs.get(jid)
            if not j:
                return None
            return {
                "id": j.id,
                "status": j.status,
                "percent": j.percent,
                "stage": j.stage,
                "logs": list(j.logs),
                "error": j.error,
                "result": dict(j.result),
            }

    def _read_system_clipboard(self) -> str:
        if self.info.key == "windows":
            ps = str(self.info.powershell_exe or "powershell.exe")
            proc = subprocess.run(
                [ps, "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=6,
                creationflags=no_window_flags(),
            )
            return keystore.clean_key(proc.stdout) if proc.returncode == 0 else ""
        if self.info.key == "macos":
            proc = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=5)
            return keystore.clean_key(proc.stdout) if proc.returncode == 0 else ""
        for cmd in (["wl-paste", "-n"], ["xclip", "-selection", "clipboard", "-o"], ["xsel", "--clipboard", "--output"]):
            if shutil.which(cmd[0]):
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if proc.returncode == 0 and proc.stdout:
                    return keystore.clean_key(proc.stdout)
        return ""

    def _pick_folder(self, current: str, title: str = "Çalışma klasörünü seçin") -> str | None:
        initial = current if current and Path(current).is_dir() else str(self._workdir)
        if self._webview_window is not None:
            try:
                import webview

                chosen = self._webview_window.create_file_dialog(webview.FOLDER_DIALOG, directory=initial)
                if chosen:
                    return str(chosen[0] if isinstance(chosen, (list, tuple)) else chosen)
                return None
            except Exception:
                pass

        if self.info.key == "windows":
            ps = str(self.info.powershell_exe or "powershell.exe")
            q = keystore.ps_single_quote(initial)
            script = (
                "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                "Add-Type -AssemblyName System.Windows.Forms; "
                "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
                f"$d.Description = {keystore.ps_single_quote(title)}; "
                "$d.ShowNewFolderButton = $true; "
                f"$d.SelectedPath = {q}; "
                "if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { [Console]::Out.Write($d.SelectedPath) }"
            )
            proc = subprocess.run(
                [ps, "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                creationflags=no_window_flags(),
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip()
            return None

        if self.info.key == "macos":
            proc = subprocess.run(
                ["osascript", "-e", f"POSIX path of (choose folder with prompt {json.dumps(title, ensure_ascii=False)})"],
                capture_output=True,
                text=True,
                timeout=120,
            )
            return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None

        for cmd in (
            ["zenity", "--file-selection", "--directory", f"--title={title}", f"--filename={initial}/"],
            ["kdialog", "--title", title, "--getexistingdirectory", initial],
        ):
            if shutil.which(cmd[0]):
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
                if proc.returncode == 0 and proc.stdout.strip():
                    return proc.stdout.strip()
        return None

    @staticmethod
    def _quota_error(result: evren_api.ApiResult) -> str:
        if result.network_kind == "dns":
            return "EVREN API adresi DNS’te çözülemedi. Kota sorgusu EVREN’e ulaşmadı."
        if result.network_kind == "timeout":
            return "EVREN API zamanında yanıt vermedi. Kotayı biraz sonra yeniden yenileyin."
        if result.network_kind == "connection":
            return "EVREN API bağlantısı kurulamadı."
        if result.status == 401:
            return "EVREN API anahtarını doğrulayamadı. Bağlantı anahtarınızı kontrol edin."
        if result.status == 403 and result.code == "terms":
            return "EVREN, kota sorgusu için güncel kullanım şartlarının kabul edilmesini istiyor."
        if result.status == 403:
            return "EVREN kota sorgusuna erişim vermedi (HTTP 403)."
        if result.status == 429:
            return "EVREN kota sorgusunu geçici olarak sınırladı (HTTP 429). Biraz sonra yeniden deneyin."
        return "EVREN kotası alınamadı. Biraz sonra yeniden deneyin."

    def handle_post(self, route: str, payload: dict) -> tuple[int, dict]:
        if route == "/api/check-update":
            return 200, self.updater.check_now()

        if route == "/api/maximize":
            if self._webview_window is None:
                return 200, {"status": "unavailable"}
            self._webview_window.maximize()
            return 200, {"status": "ok"}

        if route == "/api/export-history":
            password = payload.get("password")
            if not isinstance(password, str) or not password or len(password) > 512 or "\x00" in password:
                return 200, {"status": "error", "message": "Arşiv için bir parola belirleyin."}
            folder = self._pick_folder(str(self.info.home), "Sohbet yedeğinin klasörünü seçin")
            if not folder:
                return 200, {"status": "cancelled"}
            try:
                archive, count = history_backup.export_history(
                    ai_ecosystem.claude_config_dir(self.info), Path(folder), password,
                )
            except FileNotFoundError as exc:
                if exc.filename is None:
                    return 200, {"status": "error", "message": str(exc)}
                return 200, {"status": "error", "message": "Sohbet kayıtları veya hedef klasör açılırken değişti."}
            except (OSError, ValueError):
                return 200, {"status": "error", "message": "Arşiv yazılamadı. Hedef klasörü ve boş alanı kontrol edin."}
            return 200, {"status": "ok", "path": str(archive), "count": count}

        if route == "/api/reveal-key":
            password = payload.get("password")
            if not isinstance(password, str) or not password or len(password) > 512 or "\x00" in password:
                return 200, {"status": "error", "message": "İşletim sistemi parolanızı girin."}
            if not self._key_auth_lock.acquire(blocking=False):
                return 200, {"status": "error", "message": "Bir doğrulama zaten sürüyor."}
            try:
                if time.monotonic() < self._key_auth_retry_at:
                    return 200, {"status": "error", "message": "Birkaç saniye bekleyip tekrar deneyin."}
                try:
                    verified = platform_auth.verify_password(self.info.key, password)
                except platform_auth.AuthenticationUnavailable:
                    return 200, {"status": "error", "message": "Bu oturumda işletim sistemi parolası doğrulanamıyor."}
                if not verified:
                    self._key_auth_retry_at = time.monotonic() + 2
                    return 200, {"status": "error", "message": "İşletim sistemi parolası doğrulanamadı."}
                key = keystore.read_key(self.info)
                if not key:
                    return 200, {"status": "error", "message": "Kayıtlı EVREN anahtarı bulunamadı."}
                return 200, {"status": "ok", "key": key}
            finally:
                self._key_auth_lock.release()

        if route == "/api/open-url":
            kind = payload.get("kind")
            url_map = {
                "keys": evren_api.KEYS_PAGE,
                "github": evren_api.GITHUB_PAGE,
                "issues": f"https://github.com/{updates.REPOSITORY}/issues",
                "x": "https://x.com/turanka1919",
                "instagram": "https://www.instagram.com/tarihcituranx",
                "releases": updates.RELEASES,
                "site": evren_api.SITE,
            }
            webbrowser.open(url_map.get(str(kind), evren_api.SITE))
            return 200, {"status": "ok"}

        if route == "/api/clipboard":
            return 200, {"text": self._read_system_clipboard()}

        if route == "/api/pick-folder":
            picked = self._pick_folder(str(payload.get("current") or ""))
            if picked:
                self._workdir = Path(picked)
            return 200, {"path": picked}

        if route == "/api/quota":
            key = keystore.read_key(self.info)
            if not key:
                return 200, {"status": "error", "message": "Kotayı sorgulamak için önce EVREN anahtarınızı doğrulayın."}
            model = payload.get("model")
            model = model if isinstance(model, str) and 0 < len(model) <= 200 else None
            selected = next((entry for entry in self._models_cache if entry["id"] == model), None)
            try:
                if selected:
                    panel_status.select_model(self.info, selected["id"], selected["context_length"])
            except OSError:
                pass
            result = evren_api.get_quota(key, model) if model else evren_api.get_quota(key)
            if not result.ok or not isinstance(result.data, dict):
                return 200, {"status": "error", "message": self._quota_error(result)}
            try:
                panel_status.record_quota(self.info, result.data, model)
            except OSError:
                pass
            fields = (
                "daily_remaining_tokens", "daily_limit_tokens", "daily_used_tokens", "daily_reset_at",
                "remaining_cr", "held_cr", "used_tokens", "cap", "window_minutes", "reset_at",
                "usage_ratio", "level", "concurrent_requests", "concurrency_limit", "model",
                "model_concurrent_requests", "model_concurrency_limit", "fair_share_active",
            )
            return 200, {"status": "ok", "quota": {field: result.data.get(field) for field in fields}}

        if route == "/api/start-install":
            def work(log: Callable[[str], None], progress: Callable[[int, str], None]) -> dict:
                progress(3, "Sistem ve mevcut kurulum kontrol ediliyor...")
                claude_path = claude_setup.install_claude(self.info, log=log, progress=progress)
                progress(92, "Ortak beceri kütüphanesi eşitleniyor...")
                log("EVREN becerisi ve bilgisayardaki ortak beceriler eşitleniyor...")
                rep = ai_ecosystem.sync_skills(self.info)
                self._ecosystem_cache = rep
                if rep.imported_skills:
                    log(f"{len(rep.imported_skills)} mevcut beceri TuranX Code'a bağlandı.")
                log(f"Toplam aktif beceri sayısı: {len(rep.all_claude_skills)}")
                progress(100, "Kurulum tamamlandı")
                return {
                    "claude_path": str(claude_path),
                    "total_skills": len(rep.all_claude_skills),
                    "imported_skills": len(rep.imported_skills),
                }

            return 200, {"job_id": self._spawn_job(work)}

        if route == "/api/verify-key":
            key = keystore.clean_key(str(payload.get("key") or ""))
            if not key:
                return 200, {"status": "error", "message": "Lütfen önce kopyaladığınız anahtarı kutuya yapıştırın."}
            if not keystore.looks_like_key(key):
                return 200, {
                    "status": "error",
                    "message": f"Bu metin bir EVREN anahtarına benzemiyor. Anahtar '{keystore.KEY_PREFIX}' ile başlamalıdır.",
                }

            res = evren_api.list_models(key)
            need_terms = res.code == "terms" or (res.status == 403 and not res.code)
            if not need_terms and not res.ok:
                return 200, {"status": "error", "message": evren_api.friendly_error(res)}

            st = evren_api.terms_status(key)
            if need_terms or (st.ok and not st.data.get("accepted", True)):
                tx = evren_api.terms_text(key)
                if not tx.ok:
                    return 200, {"status": "error", "message": "Kullanım şartları metni alınamadı. Biraz sonra tekrar deneyin."}
                ver = int((st.data if st.ok else {}).get("current_version") or tx.data.get("version") or 1)
                self._pending_key = key
                return 200, {
                    "status": "terms_required",
                    "terms_version": ver,
                    "terms_content": str(tx.data.get("content") or ""),
                }

            how = keystore.save_key(self.info, key)
            self._pending_key = None
            self._models_cache = _serialize_models(res.data.get("data") or [])
            return 200, {"status": "ok", "storage_method": how, "models": self._public_models()}

        if route == "/api/accept-terms":
            if not payload.get("agreed") or not self._pending_key:
                return 200, {"status": "error", "message": "Devam etmek için kullanım şartlarını onaylamanız gerekir."}
            key = self._pending_key
            version = int(payload.get("version") or 1)
            acc = evren_api.accept_terms(key, version)
            if not acc.ok:
                return 200, {"status": "error", "message": "Kullanım şartları onaylanamadı. Tekrar deneyin."}
            res = evren_api.list_models(key)
            if not res.ok:
                return 200, {"status": "error", "message": evren_api.friendly_error(res)}
            how = keystore.save_key(self.info, key)
            self._pending_key = None
            self._models_cache = _serialize_models(res.data.get("data") or [])
            return 200, {"status": "ok", "storage_method": how, "models": self._public_models()}

        if route == "/api/sync-skills":
            eco = self._ecosystem_dict(force_sync=True)
            return 200, {"status": "ok", "ecosystem": eco}

        if route == "/api/doctor":
            checks = [{"ok": ok, "text": txt} for ok, txt in claude_setup.doctor(self.info)]
            tools = [
                {"id": t.id, "label": t.label, "installed": t.installed, "version": t.version, "winget_id": t.winget_id}
                for t in bootstrap.detect_dev_tools(self.info)
            ]
            return 200, {"status": "ok", "checks": checks, "dev_tools": tools, "ecosystem": self._ecosystem_dict(False)}

        if route == "/api/install-tools":
            mode = str(payload.get("mode") or "auto")
            workdir = Path(str(payload.get("workdir") or self._workdir))
            self._workdir = workdir
            rep = self._ecosystem_cache or ai_ecosystem.sync_skills(self.info)
            self._ecosystem_cache = rep
            tools_now = bootstrap.detect_dev_tools(self.info)
            clis_now = ai_ecosystem.detect_ai_clis(self.info)

            if mode == "auto":
                wanted = list(payload.get("tools") or [t.id for t in tools_now if not t.installed])

                def auto_work(log: Callable[[str], None], progress: Callable[[int, str], None]) -> dict:
                    outcomes = bootstrap.install_missing_tools(self.info, wanted, log=log, progress=progress)
                    refreshed = bootstrap.detect_dev_tools(self.info)
                    return {
                        "outcomes": outcomes,
                        "dev_tools": [
                            {"id": t.id, "label": t.label, "installed": t.installed, "version": t.version, "winget_id": t.winget_id}
                            for t in refreshed
                        ],
                    }

                return 200, {"status": "job", "job_id": self._spawn_job(auto_work)}

            md_path = bootstrap.write_bootstrap_md(self.info, workdir, rep, tools_now, clis_now)
            if mode == "cli":
                cid = str(payload.get("cli_id") or "")
                chosen = next((c for c in clis_now if c.id == cid and c.installed), None)
                if not chosen:
                    return 200, {"status": "error", "message": "Seçilen AI CLI aracı sistemde bulunamadı."}
                bootstrap.launch_external_ai_bootstrap(self.info, chosen, workdir, md_path)
                return 200, {"status": "launched", "message": f"{chosen.name} ortam kurulum göreviyle yeni pencerede açıldı."}

            # mode == "evren"
            claude_bin = pi.find_claude(self.info)
            if not claude_bin:
                return 200, {"status": "error", "message": "Önce Claude Code kurulum adımını tamamlayın."}
            model_obj = self._pick_model(str(payload.get("model_id") or ""))
            if not model_obj:
                return 200, {"status": "error", "message": "Önce API anahtarınızı doğrulayıp bir model seçin."}
            settings = claude_setup.build_settings(self.info, model_obj)
            prompt = bootstrap.build_evren_bootstrap_prompt(md_path)
            claude_setup.launch(
                self.info,
                claude_bin,
                settings,
                workdir,
                f"TuranX Code — Ortam Kurulumu ({model_obj['id']})",
                initial_prompt=prompt,
                synced_skills=rep.all_claude_skills,
            )
            return 200, {"status": "launched", "message": "TuranX Code ortam kurulum göreviyle yeni pencerede açıldı."}

        if route == "/api/launch":
            permission_mode = payload.get("permission_mode", "manual")
            if not isinstance(permission_mode, str) or permission_mode not in claude_setup.PERMISSION_MODES:
                return 200, {"status": "error", "message": "Geçerli bir izin modu seçin."}
            claude_bin = pi.find_claude(self.info)
            if not claude_bin:
                return 200, {"status": "error", "message": "Claude Code bulunamadı. Kurulum adımını yeniden çalıştırın."}
            model_obj = self._pick_model(str(payload.get("model_id") or ""))
            if not model_obj:
                return 200, {"status": "error", "message": "Geçerli bir model seçilemedi. Anahtarınızı kontrol edin."}
            workdir = Path(str(payload.get("workdir") or self._workdir))
            self._workdir = workdir
            rep = self._ecosystem_cache or ai_ecosystem.sync_skills(self.info)
            self._ecosystem_cache = rep
            settings = claude_setup.build_settings(self.info, model_obj)
            claude_setup.launch(
                self.info,
                claude_bin,
                settings,
                workdir,
                f"TuranX Code — {model_obj['id']}",
                synced_skills=rep.all_claude_skills,
                permission_mode=permission_mode,
            )
            return 200, {"status": "ok"}

        if route == "/api/prefs":
            mode = payload.get("permission_mode")
            remember = payload.get("remember_permission")
            if mode is not None and (not isinstance(mode, str) or mode not in claude_setup.PERMISSION_MODES):
                return 200, {"status": "error", "message": "Geçerli bir izin modu seçin."}
            if remember is not None and not isinstance(remember, bool):
                return 200, {"status": "error", "message": "Geçersiz hatırlama değeri."}
            with self._lock:
                if isinstance(mode, str):
                    self._prefs["permission_mode"] = mode
                if isinstance(remember, bool):
                    self._prefs["remember_permission"] = remember
                if not self._write_prefs():
                    return 200, {"status": "error", "message": "Tercih kaydedilemedi."}
                prefs = dict(self._prefs)
            return 200, {"status": "ok", "prefs": prefs}

        return 404, {"status": "error", "message": "Bilinmeyen uç nokta"}

    def _pick_model(self, model_id: str) -> dict | None:
        if not self._models_cache:
            key = keystore.read_key(self.info)
            if key:
                self._load_models(key)
        if not self._models_cache:
            return None
        for m in self._models_cache:
            if m["id"] == model_id:
                return m["raw"]
        return self._models_cache[0]["raw"]


def _enable_windows_dpi_and_dark_mode() -> None:
    if sys.platform != "win32":
        return
    try:
        # Per-Monitor DPI V2 (-4)
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def _apply_dark_titlebar_to_foreground() -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if hwnd:
            val = ctypes.c_int(1)
            # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def _find_app_browser(info: PlatformInfo) -> Path | None:
    if info.key == "windows":
        pf = Path(os.environ.get("ProgramFiles") or "C:/Program Files")
        pf86 = Path(os.environ.get("ProgramFiles(x86)") or "C:/Program Files (x86)")
        local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
        candidates = [
            pf86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Google" / "Chrome" / "Application" / "chrome.exe",
            local / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]
        for c in candidates:
            if c.is_file():
                return c
        return None
    for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        w = shutil.which(name)
        if w:
            return Path(w)
    return None


def run_desktop_ui(info: PlatformInfo) -> int:
    """Önce yerel WebView2 (`pywebview`) penceresini dener; yoksa çerçevesiz `--app` moduna düşer."""
    _enable_windows_dpi_and_dark_mode()
    srv = EvrenUiServer(info)
    srv.start()
    try:
        srv.updater.start()
        try:
            import webview

            win = webview.create_window(
                pi.APP_NAME,
                srv.launch_url,
                width=900,
                height=640,
                min_size=(820, 580),
                background_color="#04091A",
                text_select=True,
            )
            srv.attach_webview_window(win)
            icon_file = str(resource_path("assets/evren-256.png")) if info.key != "windows" else None

            def on_shown() -> None:
                _apply_dark_titlebar_to_foreground()

            win.events.shown += on_shown
            webview.start(icon=icon_file, debug=False)
            return 0
        except Exception:
            pass

        # Yedek: Edge / Chrome çerçevesiz `--app` uygulama penceresi ya da varsayılan tarayıcı
        app_browser = _find_app_browser(info)
        if app_browser:
            profile_dir = info.cache_dir / "app-window"
            profile_dir.mkdir(parents=True, exist_ok=True)
            proc = subprocess.Popen([
                str(app_browser),
                f"--app={srv.launch_url}",
                "--window-size=900,640",
                f"--user-data-dir={profile_dir}",
                "--no-first-run",
                "--no-default-browser-check",
            ])
            proc.wait()
            return 0

        webbrowser.open(srv.launch_url)
        # Tarayıcı sekmesi açık olduğu sürece heartbeat bekle (30 sn sessizlikte kapan)
        srv._last_heartbeat = time.monotonic()
        while time.monotonic() - srv._last_heartbeat < 45:
            time.sleep(2)
        return 0
    finally:
        srv.updater.stop()
        srv.stop()
