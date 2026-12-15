"""İsteğe bağlı yerel hata kaydı uç noktaları."""
from __future__ import annotations

import webbrowser
from typing import TYPE_CHECKING

from ... import error_log, updates
from ..routes import Response, error, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer


@router.post("/api/error-log")
def error_log_state(server: "EvrenUiServer", payload: dict) -> Response:
    items = error_log.entries()
    return 200, {"status": "ok", "enabled": error_log.enabled(), "count": len(items),
                 "entries": list(reversed(items[-20:])), "report": error_log.report()}


@router.post("/api/error-log/settings")
def error_log_settings(server: "EvrenUiServer", payload: dict) -> Response:
    value = payload.get("enabled")
    if not isinstance(value, bool):
        return error("Geçersiz seçim.")
    if server.prefs.update(error_log=value) is None:
        return error("Ayar kaydedilemedi.")
    error_log.set_enabled(value)
    if not value:
        error_log.clear()
    return 200, {"status": "ok", "enabled": value}


@router.post("/api/error-log/clear")
def error_log_clear(server: "EvrenUiServer", payload: dict) -> Response:
    error_log.clear()
    return 200, {"status": "ok"}


@router.post("/api/error-log/client")
def error_log_client(server: "EvrenUiServer", payload: dict) -> Response:
    """Arayüzde (JavaScript) yakalanan hata. Kayıt kapalıysa yok sayılır."""
    message = payload.get("message")
    where = payload.get("where")
    detail = payload.get("detail")
    if not isinstance(message, str) or not message.strip():
        return error("Boş hata.")
    error_log.record("arayüz", message[:600], None, where[:200] if isinstance(where, str) else "",
                     detail[:1500] if isinstance(detail, str) else "")
    return 200, {"status": "ok"}


@router.post("/api/report-detection")
def report_detection(server: "EvrenUiServer", payload: dict) -> Response:
    """Sistem yanlış tanındıysa: tespit edilen değerlerle doldurulmuş GitHub bildirimi (kullanıcı gönderir)."""
    import platform
    import urllib.parse
    info = server.info
    lines = [
        f"- Tespit edilen işletim sistemi: {info.label}",
        f"- Mimari: {info.native_arch}",
        f"- Sistem derlemesi / çekirdek: {info.system_build or '—'}",
        f"- Python platform bilgisi: {platform.platform()}",
        f"- TuranX Code: {updates.installed_version()}",
    ]
    body = ("TuranX Code bilgisayarımı yanlış tanıdı.\n\n**Doğrusu:** (buraya yazın, örn. Windows 11 24H2, 64 bit)\n\n"
            "**TuranX Code’un tespit ettiği:**\n" + "\n".join(error_log.scrub(line) for line in lines) + "\n")
    url = f"https://github.com/{updates.REPOSITORY}/issues/new?" + urllib.parse.urlencode({"title": "Sistem yanlış tanındı", "body": body})
    webbrowser.open(url)
    return 200, {"status": "ok"}


@router.post("/api/error-log/report-issue")
def error_log_issue(server: "EvrenUiServer", payload: dict) -> Response:
    if not error_log.entries():
        return error("Gönderilecek hata kaydı yok.")
    webbrowser.open(error_log.issue_url(updates.REPOSITORY))
    return 200, {"status": "ok"}
