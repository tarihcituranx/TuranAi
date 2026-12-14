"""Evren Code — kurulum sihirbazı, başlatıcı ve gömülü `--api` CLI giriş noktası."""
from __future__ import annotations

import ctypes
import json
import sys

from core import ai_ecosystem, bootstrap, claude_setup, evren_api, panel_status, system_tray, updates
from core import platform_info as pi
from core import ui_server


def _attach_windows_console_if_parent() -> None:
    """`--windowed` derlenmiş EXE bir terminalden `--api` veya `--selftest` ile çağrıldığında konsola bağlanır."""
    if sys.platform != "win32":
        return
    try:
        # Eğer stdout zaten bir pipe'a yönlendirilmişse (Claude Code alt süreci gibi) dokunma!
        if sys.stdout is not None and hasattr(sys.stdout, "fileno"):
            try:
                sys.stdout.fileno()
                return
            except Exception:
                pass
        if ctypes.windll.kernel32.AttachConsole(-1):
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
    except Exception:
        pass


def _force_utf8_stdio() -> None:
    """Windows konsolu cp1252 kullansa bile Türkçe karakterlerin çökmesini önler."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def selftest() -> int:
    _force_utf8_stdio()
    info = pi.detect()
    print("Sistem:", info.label, f"({info.native_arch}, 64-bit={info.is_64bit_os})")
    print("Ayar klasörü:", info.config_dir)
    print("Kalıcı kurulum klasörü:", info.install_dir)
    print("Claude Code:", pi.find_claude(info))
    clis = [c.name for c in ai_ecosystem.detect_ai_clis(info) if c.installed]
    print("Tespit edilen AI CLI'lar:", ", ".join(clis) or "yok")
    tools = [f"{t.id}={'var' if t.installed else 'yok'}" for t in bootstrap.detect_dev_tools(info)]
    print("Geliştirici araçları:", ", ".join(tools))
    fake = {"id": "test-model", "context_length": 128000, "capabilities": {"tools": True, "thinking": True}}
    p = claude_setup.build_settings(info, fake)
    print("Ayar dosyası:", p)
    print(p.read_text(encoding="utf-8"))
    return 0


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--api":
        _attach_windows_console_if_parent()
        return evren_api.run_cli(sys.argv[2:])

    if "--selftest" in sys.argv:
        _attach_windows_console_if_parent()
        return selftest()

    if sys.argv[1:] == ["--version"]:
        _attach_windows_console_if_parent()
        print(updates.installed_version())
        return 0

    info = pi.detect()
    if sys.argv[1:] == ["--panel-status"]:
        print(json.dumps(panel_status.refresh(info), ensure_ascii=False))
        return 0
    if sys.argv[1:] == ["--install-panel"]:
        system_tray.install_cinnamon(info)
        return 0
    if sys.argv[1:] == ["--panel-tray"]:
        return system_tray.run_tray(info)
    try:
        system_tray.launch_background(info)
    except OSError:
        pass
    return ui_server.run_desktop_ui(info)


if __name__ == "__main__":
    sys.exit(main())
