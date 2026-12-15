"""Güncelleme, pencere, dış bağlantılar ve sohbet yedeği uç noktaları."""
from __future__ import annotations

import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING

from ... import ai_ecosystem, evren_api, history_backup, updates
from .. import dialogs, validate
from ..routes import Response, error, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer

# Arayüz yalnız bu adlarla bağlantı açabilir; adres arayüzden gelmez.
EXTERNAL_LINKS = {
    "keys": evren_api.KEYS_PAGE,
    "github": evren_api.GITHUB_PAGE,
    "issues": f"https://github.com/{updates.REPOSITORY}/issues",
    "x": "https://x.com/turanka1919",
    "instagram": "https://www.instagram.com/tarihcituranx",
    "releases": updates.RELEASES,
    "site": evren_api.SITE,
    # EVREN LLM API'nin resmî, etkileşimli OpenAPI (Swagger) belgesi
    "evren-api-docs": "https://evren-llmapi.ssyz.org.tr/docs",
    # Hukuki belgelerin tam metinleri
    "doc-kvkk": f"https://github.com/{updates.REPOSITORY}/blob/main/KVKK_AYDINLATMA_METNI.md",
    "doc-privacy": f"https://github.com/{updates.REPOSITORY}/blob/main/PRIVACY.md",
    "doc-terms": f"https://github.com/{updates.REPOSITORY}/blob/main/KULLANIM_KOSULLARI_VE_SORUMLULUK_REDDI.md",
    # Hakkında penceresindeki çalışmalar
    "work-3xui": "https://github.com/MHSanaei/3x-ui/pulls?q=is%3Apr+author%3Atarihcituranx",
    "work-easyeffects": "https://github.com/wwmm/easyeffects",
    "work-gtfs": "https://github.com/tarihcituranx/Samsun-GTFS-RT",
    "work-turanx": f"https://github.com/{updates.REPOSITORY}",
}


@router.post("/api/check-update")
def check_update(server: "EvrenUiServer", payload: dict) -> Response:
    return 200, server.updater.check_now()


def _unmaximize(window) -> None:
    """pywebview'in restore() işlevi Linux'ta (GTK) yalnız simge durumundan geri getirir,
    büyütmeyi kaldırmaz; orada GTK penceresinin kendi unmaximize'ı kullanılır."""
    gtk_window = getattr(getattr(window, "native", None), "window", None)
    if gtk_window is not None and hasattr(gtk_window, "unmaximize"):
        from gi.repository import GLib
        GLib.idle_add(gtk_window.unmaximize)
        return
    window.restore()


@router.post("/api/maximize")
def maximize(server: "EvrenUiServer", payload: dict) -> Response:
    """Pencereyi büyütür ya da (zaten büyükse) eski boyutuna döndürür."""
    if server.webview_window is None:
        return 200, {"status": "unavailable"}
    if server.window_maximized:
        _unmaximize(server.webview_window)
        server.window_maximized = False
    else:
        server.webview_window.maximize()
        server.window_maximized = True
    return 200, {"status": "ok", "maximized": server.window_maximized}


@router.post("/api/open-url")
def open_url(server: "EvrenUiServer", payload: dict) -> Response:
    url = EXTERNAL_LINKS.get(payload.get("kind") if isinstance(payload.get("kind"), str) else "")
    if url is None:
        return error("Bilinmeyen bağlantı.")
    webbrowser.open(url)
    return 200, {"status": "ok"}


@router.post("/api/export-history")
def export_history(server: "EvrenUiServer", payload: dict) -> Response:
    password = validate.password(payload.get("password"))
    if password is None:
        return error("Arşiv için bir parola belirleyin.")
    folder = dialogs.pick_folder(server.info, server.webview_window, server.info.home, "Sohbet yedeğinin klasörünü seçin")
    if not folder:
        return 200, {"status": "cancelled"}
    try:
        archive, count = history_backup.export_history(ai_ecosystem.claude_config_dir(server.info), Path(folder), password)
    except FileNotFoundError as exc:
        if exc.filename is None:
            return error(str(exc))
        return error("Yedek alınırken sohbet kayıtları ya da klasör değişti. Tekrar deneyin.")
    except (OSError, ValueError):
        return error("Arşiv yazılamadı. Hedef klasörü ve boş alanı kontrol edin.")
    return 200, {"status": "ok", "path": str(archive), "count": count}
