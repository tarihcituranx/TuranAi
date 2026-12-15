"""İsteğe bağlı yerel hata kaydı.

- Varsayılan olarak KAPALI; kullanıcı Sorun giderme'den açar.
- Kayıtlar yalnız bu bilgisayarda, ayar klasöründeki `errors.jsonl` dosyasında tutulur.
- Yazılmadan önce kişisel bilgiler temizlenir: ev klasörü ve kullanıcı adı, API
  anahtarına benzeyen uzun diziler, e-posta ve IP adresleri.
- Hiçbir şey kendiliğinden gönderilmez. Kullanıcı raporu görüp isterse kendisi
  GitHub'da sorun bildirimi olarak paylaşır.
"""
from __future__ import annotations

import getpass
import json
import os
import platform
import re
import threading
import time
import traceback
import urllib.parse
from pathlib import Path

MAX_ENTRIES = 200
MAX_FIELD = 4000
FILE_NAME = "errors.jsonl"

_LOCK = threading.Lock()
_state: dict = {"path": None, "enabled": False, "home": "", "user": "", "version": ""}

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_IPV4 = re.compile(r"\b(\d{1,3})\.(\d{1,3})\.\d{1,3}\.\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}\b", re.I)
# Anahtar, belirteç, parola gibi görünen uzun diziler ve "key=..." biçimleri.
_SECRET_PAIR = re.compile(r"(?i)\b(api[_-]?key|x-api-key|token|password|parola|secret|authorization)(\s*[:=]\s*|\"\s*:\s*\")([^\s\"',;]+)")
_LONG_TOKEN = re.compile(r"\b(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{28,}\b")


def configure(config_dir: Path, enabled: bool, version: str = "") -> None:
    home = str(Path.home())
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = ""
    with _LOCK:
        _state.update(path=config_dir / FILE_NAME, enabled=bool(enabled), home=home, user=user, version=version)


def set_enabled(enabled: bool) -> None:
    with _LOCK:
        _state["enabled"] = bool(enabled)


def enabled() -> bool:
    return bool(_state["enabled"])


def scrub(text: str) -> str:
    """Kişisel ve gizli bilgileri metinden çıkarır."""
    if not text:
        return ""
    text = str(text)
    home, user = _state["home"], _state["user"]
    if home:
        text = text.replace(home, "~").replace(home.replace("\\", "/"), "~")
    text = _SECRET_PAIR.sub(lambda m: f"{m.group(1)}{m.group(2)}***", text)
    text = _LONG_TOKEN.sub("***", text)
    text = _EMAIL.sub("<e-posta>", text)
    text = _IPV4.sub(lambda m: f"{m.group(1)}.{m.group(2)}.x.x", text)
    text = _IPV6.sub("<ipv6>", text)
    if user and len(user) >= 3:
        text = re.sub(rf"(?<![\w]){re.escape(user)}(?![\w])", "<kullanıcı>", text)
    return text[:MAX_FIELD]


def _system() -> str:
    return f"{platform.system()} {platform.release()} ({platform.machine()})"


def record(kind: str, message: str, exc: BaseException | None = None, where: str = "", detail: str = "") -> None:
    """Kayıt açıksa bir hata satırı ekler; kapalıysa hiçbir şey yapmaz."""
    if not _state["enabled"] or _state["path"] is None:
        return
    if exc is not None:
        frames = traceback.format_exception(type(exc), exc, exc.__traceback__)
        detail = "".join(frames[-12:])
    entry = {
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": _state["version"],
        "system": _system(),
        "kind": scrub(kind)[:40],
        "where": scrub(where)[:200],
        "message": scrub(message)[:600],
        "detail": scrub(detail),
    }
    try:
        with _LOCK:
            path: Path = _state["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            lines = _read_lines(path)[-(MAX_ENTRIES - 1):]
            lines.append(json.dumps(entry, ensure_ascii=False))
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
            if os.name != "nt":
                os.chmod(tmp, 0o600)
            os.replace(tmp, path)
    except OSError:
        pass


def _read_lines(path: Path) -> list[str]:
    try:
        return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def entries() -> list[dict]:
    path = _state["path"]
    if path is None:
        return []
    result = []
    for line in _read_lines(path):
        try:
            item = json.loads(line)
            if isinstance(item, dict):
                result.append(item)
        except ValueError:
            continue
    return result


def clear() -> None:
    path = _state["path"]
    if path is not None:
        with _LOCK:
            try:
                path.unlink()
            except FileNotFoundError:
                pass


def report(limit: int = 10) -> str:
    """Kullanıcının göreceği ve isterse paylaşacağı düz metin rapor (en yeni kayıtlar)."""
    items = entries()[-limit:]
    if not items:
        return ""
    head = f"TuranX Code {_state['version']} · {_system()}\n"
    parts = [head]
    for item in reversed(items):
        parts.append(f"[{item.get('time')}] {item.get('kind')} {item.get('where')}\n{item.get('message')}")
        if item.get("detail"):
            parts.append(item["detail"].rstrip())
        parts.append("")
    return "\n".join(parts).strip() + "\n"


def issue_url(repository: str, limit: int = 5, max_length: int = 6000) -> str:
    """Raporu önceden dolduran GitHub sorun bildirimi adresi (gönderme işini kullanıcı yapar)."""
    text = report(limit)
    while len(text) > max_length and limit > 1:
        limit -= 1
        text = report(limit)
    text = text[:max_length]
    body = ("Ne yapıyordunuz, ne oldu? (Buraya kısaca yazın)\n\n"
            "<details><summary>Hata kaydı</summary>\n\n```\n" + text + "```\n</details>\n")
    query = urllib.parse.urlencode({"title": "Hata bildirimi", "body": body})
    return f"https://github.com/{repository}/issues/new?{query}"
