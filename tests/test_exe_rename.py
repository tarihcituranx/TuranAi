"""EvrenCode.exe → TuranXCode.exe geçişi."""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path
from unittest import mock

from core import claude_setup, updates
from core import platform_info as pi


def _windows_info(tmp_path: Path) -> pi.PlatformInfo:
    home = tmp_path / "home"
    local = home / "AppData" / "Local"
    return pi.PlatformInfo(
        key="windows", label="Windows 11", arch="AMD64", native_arch="x64", is_64bit_os=True,
        home=home, config_dir=home / "AppData" / "Roaming" / "EvrenCode",
        cache_dir=local / "EvrenCode" / "cache", install_dir=local / "Programs" / "EvrenCode",
        claude_dirs=(), powershell_exe=Path("powershell.exe"),
    )


def test_entrypoint_recognises_versions_downloaded_under_the_old_name(tmp_path):
    old = tmp_path / "2.8.8"
    old.mkdir()
    (old / "EvrenCode-windows-x64.exe").write_bytes(b"x")
    new = tmp_path / "2.9.0"
    new.mkdir()
    (new / "TuranXCode-windows-x64.exe").write_bytes(b"x")
    empty = tmp_path / "stage"
    empty.mkdir()

    assert updates._entrypoint(old, updates._WINDOWS_ASSET).name == "EvrenCode-windows-x64.exe"
    assert updates._entrypoint(new, updates._WINDOWS_ASSET).name == "TuranXCode-windows-x64.exe"
    assert updates._entrypoint(empty, updates._WINDOWS_ASSET).name == "TuranXCode-windows-x64.exe"
    assert updates._prepared_version(tmp_path, updates._WINDOWS_ASSET)[0] == "2.9.0"


def test_migration_copies_running_app_points_shortcuts_and_removes_old_exe(tmp_path, monkeypatch):
    info = _windows_info(tmp_path)
    info.install_dir.mkdir(parents=True)
    legacy = info.install_dir / "EvrenCode.exe"
    legacy.write_bytes(b"old")
    running = tmp_path / "versions" / "TuranXCode-windows-x64.exe"
    running.parent.mkdir()
    running.write_bytes(b"new")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(running))

    with mock.patch("core.claude_setup.subprocess.Popen") as popen, \
         mock.patch("core.claude_setup.no_window_flags", return_value=0):
        assert claude_setup.migrate_legacy_exe(info) is True
    assert info.installed_exe.read_bytes() == b"new"
    assert not legacy.exists()
    assert str(info.installed_exe) in " ".join(popen.call_args.args[0])

    # Geçiş bir kez yapılır; eski dosya kalmadıysa hiçbir şey yapılmaz.
    with mock.patch("core.claude_setup.subprocess.Popen") as popen:
        assert claude_setup.migrate_legacy_exe(info) is False
        popen.assert_not_called()


def test_migration_does_nothing_outside_packaged_windows(tmp_path, monkeypatch):
    info = _windows_info(tmp_path)
    info.install_dir.mkdir(parents=True)
    (info.install_dir / "EvrenCode.exe").write_bytes(b"old")
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert claude_setup.migrate_legacy_exe(info) is False
    assert claude_setup.migrate_legacy_exe(replace(info, key="linux")) is False
    assert (info.install_dir / "EvrenCode.exe").exists()
