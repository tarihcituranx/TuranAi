"""Arayüzü masaüstü penceresinde açar (`pywebview`, yoksa tarayıcının uygulama penceresi)."""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING

from .. import platform_info as pi
from ..platform_info import PlatformInfo, resource_path

if TYPE_CHECKING:
    from ..ui_server import EvrenUiServer

# Tarayıcı sekmesi yedeğinde arayüz bu kadar süre ses vermezse uygulama kapanır.
_HEARTBEAT_TIMEOUT = 45


def _enable_windows_dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # Per-Monitor DPI V2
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
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), ctypes.sizeof(val))  # koyu başlık
    except Exception:
        pass


def find_app_browser(info: PlatformInfo) -> Path | None:
    if info.key == "windows":
        pf = Path(os.environ.get("ProgramFiles") or "C:/Program Files")
        pf86 = Path(os.environ.get("ProgramFiles(x86)") or "C:/Program Files (x86)")
        local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
        for candidate in (
            pf86 / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            pf / "Google" / "Chrome" / "Application" / "chrome.exe",
            local / "Google" / "Chrome" / "Application" / "chrome.exe",
        ):
            if candidate.is_file():
                return candidate
        return None
    for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def _run_webview(info: PlatformInfo, srv: "EvrenUiServer") -> bool:
    try:
        import webview
    except Exception:
        return False
    try:
        win = webview.create_window(
            pi.APP_NAME, srv.launch_url, width=980, height=700, min_size=(820, 580),
            background_color="#070B16", text_select=True,
        )
        srv.attach_webview_window(win)
        win.events.shown += _apply_dark_titlebar_to_foreground
        icon = str(resource_path("assets/evren-256.png")) if info.key != "windows" else None
        webview.start(icon=icon, debug=False)
        return True
    except Exception:
        srv.attach_webview_window(None)
        return False


def run(info: PlatformInfo, srv: "EvrenUiServer") -> int:
    """Önce yerel pencereyi dener; yoksa çerçevesiz `--app` penceresine, en son tarayıcı sekmesine düşer."""
    _enable_windows_dpi()
    if _run_webview(info, srv):
        return 0

    browser = find_app_browser(info)
    if browser:
        profile = info.cache_dir / "app-window"
        profile.mkdir(parents=True, exist_ok=True)
        subprocess.Popen([
            str(browser), f"--app={srv.launch_url}", "--window-size=980,700",
            f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
        ]).wait()
        return 0

    webbrowser.open(srv.launch_url)
    srv.touch()
    while time.monotonic() - srv.last_heartbeat < _HEARTBEAT_TIMEOUT:
        time.sleep(2)
    return 0
