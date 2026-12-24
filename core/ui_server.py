"""TuranX Code yerel arayüz sunucusu.

Bu dosya yalnız sunucunun durumunu tutar ve parçaları birbirine bağlar:
- HTTP ve güvenlik: `core/web/http.py`
- Uç noktalar: `core/web/api/*.py` (kayıt tablosu `core/web/routes.py`)
- Masaüstü penceresi: `core/web/desktop.py`
"""
from __future__ import annotations

import json
import secrets
import threading
import time
import urllib.parse
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import agents, ai_ecosystem, bootstrap, claude_setup, error_log, evren_api, keystore, platform_stats, updates
from . import platform_info as pi
from .platform_info import PlatformInfo, resource_path
from .web import api as _api  # noqa: F401  (uç noktaları kaydeder)
from .web import desktop, models
from .web.http import make_handler
from .web.jobs import JobRegistry
from .web.prefs import PrefsStore
from .web.routes import router

# Eski adlar: testler ve dışarıdan kullananlar için korunur.
_serialize_models = models.serialize_models
_parameter_size = models.parameter_size


class EvrenUiServer:
    def __init__(self, info: PlatformInfo) -> None:
        self.info = info
        self.updater = updates.AutomaticUpdater(info)
        self.token = secrets.token_urlsafe(32)
        self.ui_dir = resource_path("ui")
        self.assets_dir = resource_path("assets")
        self.jobs = JobRegistry()
        self.prefs = PrefsStore(info.config_dir)
        error_log.configure(info.config_dir, self.prefs.snapshot().get("error_log", False), updates.installed_version())
        self.workdir: Path = claude_setup.default_workdir(info)
        saved_workdir = self.prefs.snapshot().get("workdir")
        if saved_workdir and Path(saved_workdir).is_dir():
            self.workdir = Path(saved_workdir)
        self.webview_window: Any = None
        self.pending_key: str | None = None
        self.key_auth_lock = threading.Lock()
        self.key_auth_retry_at = 0.0
        self.last_heartbeat = time.monotonic()
        self.port = 0
        self._models_lock = threading.Lock()
        self._models: list[dict] = []
        self._ecosystem: ai_ecosystem.SkillSyncReport | None = None
        self._httpd: ThreadingHTTPServer | None = None

    # ---------- Adresler ve yaşam döngüsü ----------

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def launch_url(self) -> str:
        return f"{self.base_url}/?t={urllib.parse.quote(self.token, safe='')}"

    def attach_webview_window(self, window: Any) -> None:
        self.webview_window = window

    def touch(self) -> None:
        self.last_heartbeat = time.monotonic()

    def start(self) -> None:
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self))
        self._httpd.daemon_threads = True
        self.port = int(self._httpd.server_address[1])
        threading.Thread(target=self._httpd.serve_forever, daemon=True, name="ui-http").start()

    def stop(self) -> None:
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None

    # ---------- Modeller ----------

    def set_models(self, raw_models: list[dict]) -> None:
        with self._models_lock:
            self._models = models.serialize_models(raw_models)

    def public_models(self) -> list[dict]:
        with self._models_lock:
            return models.public(self._models)

    @property
    def _models_cache(self) -> Path:
        return self.info.config_dir / "models-cache.json"

    def load_models(self, key: str, refresh: bool = False) -> bool:
        with self._models_lock:
            if self._models and not refresh:
                return True
        result = evren_api.list_models(key)
        if result.ok:
            raw = result.data.get("data") or []
            self.set_models(raw)
            self._save_models_cache(raw)
        return result.ok

    def _save_models_cache(self, raw: list[dict]) -> None:
        # Yalnız herkese açık model kataloğu yazılır; anahtar ya da kişisel bilgi yok.
        try:
            self.info.config_dir.mkdir(parents=True, exist_ok=True)
            temp = self._models_cache.with_suffix(".tmp")
            temp.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
            temp.replace(self._models_cache)
        except (OSError, TypeError, ValueError):
            pass

    def _load_models_cache(self) -> bool:
        try:
            raw = json.loads(self._models_cache.read_text(encoding="utf-8"))
            if isinstance(raw, list) and raw:
                with self._models_lock:
                    if not self._models:
                        self._models = models.serialize_models(raw)
                return True
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return False

    def warm_up(self) -> None:
        """Pencere açılırken arka planda: son model listesi diskten hemen yüklenir,
        anahtar okunur (Windows'ta yavaş), EVREN'den güncel liste çekilir."""
        self._load_models_cache()
        try:
            key = keystore.read_key(self.info)
            if key:
                self.load_models(key, refresh=True)
            self._quick_ecosystem_report()
        except Exception as exc:  # noqa: BLE001
            error_log.record("açılış", str(exc), exc, "warm_up")

    def find_model(self, model_id: str) -> dict | None:
        with self._models_lock:
            return next((m for m in self._models if m["id"] == model_id), None)

    def pick_model(self, model_id: Any) -> dict | None:
        """İstenen modelin ham verisi. Model adı verilmediyse ilk model, verilip bulunamazsa `None`."""
        with self._models_lock:
            empty = not self._models
        if empty:
            key = keystore.read_key(self.info)
            if key:
                self.load_models(key)
        with self._models_lock:
            if not self._models:
                return None
            if not model_id:
                return self._models[0]["raw"]
            found = next((m for m in self._models if m["id"] == model_id), None)
            return found["raw"] if found else None

    # ---------- Beceriler ----------

    def ecosystem_report(self, force_sync: bool = False) -> ai_ecosystem.SkillSyncReport:
        if force_sync or self._ecosystem is None:
            self._ecosystem = ai_ecosystem.sync_skills(self.info)
        return self._ecosystem

    def _quick_ecosystem_report(self) -> ai_ecosystem.SkillSyncReport:
        """Hiçbir şey yazmadan mevcut beceri durumunu okur."""
        if self._ecosystem is not None:
            return self._ecosystem
        skills_dir = ai_ecosystem.claude_skill_dir(self.info)
        existing = sorted(
            p.name for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()
        ) if skills_dir.is_dir() else []
        return ai_ecosystem.SkillSyncReport(
            shared_hub=ai_ecosystem.shared_skill_dir(self.info),
            claude_skill_dir=skills_dir,
            discovered_roots=[r for r in ai_ecosystem.candidate_skill_roots(self.info) if r.is_dir()],
            imported_skills=[],
            all_claude_skills=existing,
            distributed_to=[],
        )

    def ecosystem(self, force_sync: bool = False) -> dict:
        report = self.ecosystem_report(True) if force_sync else self._quick_ecosystem_report()
        return {
            "shared_hub": str(report.shared_hub),
            "total_skills": len(report.all_claude_skills),
            "imported_count": len(report.imported_skills),
            "skills": ai_ecosystem.skill_catalog(report),
            "discovered_roots": [str(r) for r in report.discovered_roots],
            "clis": [
                {"id": c.id, "name": c.name, "installed": c.installed, "path": str(c.path) if c.path else None}
                for c in ai_ecosystem.detect_ai_clis(self.info)
            ],
        }

    # ---------- Durum ----------

    def build_state(self, load_models: bool = True) -> dict:
        claude_bin = pi.find_claude(self.info)
        key = keystore.read_key(self.info)
        if key and load_models:
            self.load_models(key)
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
            "claude_anthropic_account": claude_setup.anthropic_account_in_use(self.info),
            "has_settings": (self.info.config_dir / "settings.json").is_file(),
            "has_key": bool(key),
            "ready": bool(claude_bin and key),
            "desktop_window": self.webview_window is not None,
            "workdir": str(self.workdir),
            "prefs": self.prefs.snapshot(),
            "agents": agents.public_list(self.info),
            "models": self.public_models(),
            "ecosystem": self.ecosystem(),
            "dev_tools": [
                {"id": t.id, "label": t.label, "installed": t.installed, "version": t.version, "winget_id": t.winget_id}
                for t in bootstrap.detect_dev_tools(self.info)
            ],
        }

    # ---------- İstek yönlendirme ----------

    def handle_get(self, route: str, query: dict[str, list[str]]) -> tuple[int, dict]:
        if route == "/api/state":
            return 200, self.build_state(load_models="quick" not in query)
        if route == "/api/models":
            key = keystore.read_key(self.info)
            if key and self.load_models(key):
                return 200, {"status": "ok", "models": self.public_models()}
            return 200, {"status": "error", "message": "EVREN model listesi alınamadı."}
        if route == "/api/live-status":
            status = platform_stats.live_status()
            return 200, {"status": "ok", **status} if status else {"status": "unavailable"}
        if route == "/api/earning-rules":
            rules = platform_stats.earning_rules()
            return 200, {"status": "ok", "rules": rules} if rules else {"status": "unavailable"}
        if route == "/api/update-info":
            return 200, self.updater.status
        if route.startswith("/api/job/"):
            job = self.jobs.get(route[len("/api/job/"):])
            return (200, job) if job else (404, {"error": "job_not_found"})
        if route == "/api/ping":
            return 200, {"ok": True}
        return 404, {"error": "not_found"}

    def handle_post(self, route: str, payload: dict) -> tuple[int, dict]:
        return router.dispatch(self, route, payload)


def run_desktop_ui(info: PlatformInfo) -> int:
    srv = EvrenUiServer(info)
    threading.excepthook = lambda args: error_log.record(
        "iş parçacığı", str(args.exc_value), args.exc_value, args.thread.name if args.thread else "")
    srv._load_models_cache()
    srv.start()
    threading.Thread(target=srv.warm_up, daemon=True, name="ui-warm-up").start()
    try:
        srv.updater.start()
        return desktop.run(info, srv)
    finally:
        srv.updater.stop()
        srv.stop()
