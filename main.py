"""TuranX Code — kurulum sihirbazı, başlatıcı ve gömülü `--api` CLI giriş noktası."""
from __future__ import annotations

import ctypes
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

if not getattr(sys, "frozen", False):
    dependencies = Path(__file__).resolve().parent / ".dependencies"
    if dependencies.is_dir():
        sys.path.insert(0, str(dependencies))

from core import ai_ecosystem, bootstrap, claude_setup, evren_api, launchers, panel_status, system_tray, updates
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
    with tempfile.TemporaryDirectory(prefix="evren-selftest-") as temp:
        test_info = replace(info, config_dir=Path(temp))
        p = claude_setup.build_settings(test_info, fake)
        print("Geçici ayar dosyası:", p)
        print(p.read_text(encoding="utf-8"))
    return 0


def main() -> int:
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--update-probe":
        import keyring
        import pyzipper
        import webview
        import yaml

        has_ui = all(pi.resource_path(path).is_file() for path in ("ui/index.html", "ui/js/main.js", "ui/css/tokens.css", "ui/fonts/onest.woff2"))
        return 0 if has_ui and updates.installed_version() == args[1] else 1

    if "--selftest" in args:
        _attach_windows_console_if_parent()
        return selftest()

    info = pi.detect()
    with updates.running_version(info):
        return run(info, args)


def run(info: pi.PlatformInfo, args: list[str]) -> int:
    if args and args[0] in ("--api", "--version"):
        _attach_windows_console_if_parent()
    forwarded = updates.launch_prepared(info, args)
    if forwarded is not None:
        return forwarded

    if args and args[0] == "--api":
        return evren_api.run_cli(args[1:])

    if args == ["--version"]:
        print(updates.installed_version())
        return 0

    if args == ["--panel-status"]:
        if info.key == "linux":
            updates.launch_background_check(info)
        print(json.dumps(panel_status.refresh(info), ensure_ascii=False))
        return 0

    if args == ["--check-update"]:
        updates.AutomaticUpdater(info).check_once()
        return 0
    if args == ["--install-panel"]:
        # Panel, veriyi ~/.local/bin/turanx-code komutundan alır; önce o hazırlanır.
        launchers.migrate(info)
        system_tray.install_cinnamon(info)
        return 0
    if args == ["--panel-tray"]:
        return system_tray.run_tray(info)
    try:
        system_tray.launch_background(info)
    except OSError:
        pass
    try:
        launchers.migrate(info)
    except OSError:
        pass
    try:
        if not claude_setup.migrate_legacy_exe(info):
            claude_setup.refresh_windows_shortcuts(info)
    except OSError:
        pass
    return ui_server.run_desktop_ui(info)


if __name__ == "__main__":
    sys.exit(main())
