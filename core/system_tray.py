"""Cinnamon paneli ve Windows/macOS sistem tepsisi başlatıcıları."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path

from . import panel_status, updates
from .platform_info import APP_NAME, PlatformInfo, no_window_flags, resource_path, try_file_lock

_CINNAMON_ID = "evren-status@tarihcituranx"


def _copy_cinnamon_applet(dest: Path) -> bool:
    dest.mkdir(parents=True, exist_ok=True)
    changed = False
    sources = {name: f"ui/cinnamon-status/{name}" for name in ("applet.js", "metadata.json", "stylesheet.css")}
    sources["icon.png"] = "assets/evren-48.png"
    for name, resource in sources.items():
        source = resource_path(resource)
        target = dest / name
        if not target.is_file() or target.read_bytes() != source.read_bytes():
            shutil.copy2(source, target)
            changed = True
    return changed


def install_cinnamon(info: PlatformInfo) -> None:
    from gi.repository import Gio, GLib

    dest = Path(GLib.get_user_data_dir()) / "cinnamon" / "applets" / _CINNAMON_ID
    _copy_cinnamon_applet(dest)

    settings = Gio.Settings.new("org.cinnamon")
    entries = settings.get_strv("enabled-applets")
    rows = [item.split(":") for item in entries]
    if any(len(row) > 3 and row[3] == _CINNAMON_ID for row in rows):
        return
    targets = ("bluetooth@cinnamon.org", "systray@cinnamon.org", "xapp-status@cinnamon.org")
    try:
        watcher = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
            "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher", None,
        )
        items = watcher.get_cached_property("RegisteredStatusNotifierItems")
        if items and any("blueman" in entry.lower() for entry in items.unpack()):
            targets = ("bluetooth@cinnamon.org", "xapp-status@cinnamon.org", "systray@cinnamon.org")
    except GLib.Error:
        pass
    anchor = next((row for target in targets for row in rows if len(row) > 3 and row[3] == target), None)
    panel, side, index = (anchor[0], anchor[1], int(anchor[2])) if anchor else ("panel1", "right", 0)
    used_ids = [int(row[4]) for row in rows if len(row) > 4 and row[4].isdigit()]
    instance = max(settings.get_int("next-applet-id"), max(used_ids, default=-1) + 1)
    for row in rows:
        if len(row) > 3 and row[:2] == [panel, side] and row[2].isdigit() and int(row[2]) >= index:
            row[2] = str(int(row[2]) + 1)
    rows.append([panel, side, str(index), _CINNAMON_ID, str(instance)])
    settings.set_int("next-applet-id", instance + 1)
    if not settings.set_strv("enabled-applets", [":".join(row) for row in rows]):
        raise RuntimeError("Cinnamon panel ayarı yazılamadı.")
    Gio.Settings.sync()


def _command() -> list[str]:
    return [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(resource_path("main.py"))]


def launch_background(info: PlatformInfo) -> None:
    if info.key == "linux" and "cinnamon" in os.environ.get("XDG_CURRENT_DESKTOP", "").casefold():
        dest = info.install_dir.parent / "cinnamon" / "applets" / _CINNAMON_ID
        if (dest / "applet.js").is_file() and _copy_cinnamon_applet(dest):
            subprocess.Popen(
                ["gdbus", "call", "--session", "--dest", "org.Cinnamon", "--object-path", "/org/Cinnamon",
                 "--method", "org.Cinnamon.ReloadXlet", _CINNAMON_ID, "APPLET"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
    elif info.key in {"windows", "macos"}:
        subprocess.Popen(
            _command() + ["--panel-tray"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=no_window_flags(),
            env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
        )


def run_tray(info: PlatformInfo) -> int:
    import pystray
    from PIL import Image

    info.cache_dir.mkdir(parents=True, exist_ok=True)
    with (info.cache_dir / "panel-tray.lock").open("a+b") as lock:
        if not try_file_lock(lock, info.key):
            return 0
        return _show_tray(info, pystray, Image)


def _show_tray(info: PlatformInfo, tray, image) -> int:
    status = panel_status.read_status(info)
    stopped = threading.Event()
    refresh_lock = threading.Lock()
    item = tray.MenuItem

    def number(value):
        return f"{value:,}".replace(",", ".") if isinstance(value, int) else "—"

    def timestamp(value):
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().strftime("%d.%m.%Y %H:%M") if value else "—"

    def usage(period):
        data = status.get("usage", {}).get(period, {})
        if not data.get("replies"):
            return "kullanılmadı"
        return f"{data['replies']} yanıt, {number(data.get('tokens'))} token"

    menu = tray.Menu(
        item(f"{APP_NAME}’u aç", lambda: subprocess.Popen(_command(), env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}), default=True),
        item(lambda _: f"Model   {status.get('model') or '—'}", None, enabled=False),
        item(lambda _: f"Bağlam   {number(status.get('context_length'))} token", None, enabled=False),
        item(lambda _: f"Günlük kalan   {number(status.get('daily_remaining_tokens'))} token", None, enabled=False),
        item(lambda _: f"Yenileme   {timestamp(status.get('daily_reset_at'))}", None, enabled=False),
        item(lambda _: f"Son sorgulama   {timestamp(status.get('checked_at'))}", None, enabled=False),
        item("EVREN ile Claude Code kullanımı", tray.Menu(*[
            item(lambda _, p=period, t=title: f"{t}: {usage(p)}", None, enabled=False)
            for period, title in (("hour", "Son 1 saat"), ("day", "Bugün"), ("week", "Bu hafta"), ("month", "Bu ay"), ("year", "Bu yıl"))
        ])),
        item("Kotayı yenile", lambda: threading.Thread(target=refresh, daemon=True).start()),
        item("Göstergeyi kapat", lambda icon, _: icon.stop()),
    )
    with image.open(resource_path("assets/evren-48.png")) as logo:
        icon = tray.Icon(APP_NAME, logo.copy(), APP_NAME, menu)

    def refresh():
        nonlocal status
        if not refresh_lock.acquire(blocking=False):
            return
        try:
            status = panel_status.refresh(info)
            title = f"{APP_NAME}\nEVREN kotası: {number(status.get('daily_remaining_tokens'))} token"
            icon.title = title
            if not stopped.is_set():
                icon.update_menu()
        finally:
            refresh_lock.release()

    notify = icon.notify if icon.HAS_NOTIFICATION else None
    updater = updates.AutomaticUpdater(info, notify)

    def periodic(current):
        current.visible = True
        updater.start()
        while not stopped.is_set():
            try:
                refresh()
            except (OSError, ValueError):
                pass
            if stopped.wait(3600):
                break

    try:
        icon.run(setup=periodic)
    finally:
        stopped.set()
        updater.stop()
    return 0
