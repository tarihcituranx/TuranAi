"""Linux/macOS başlatıcılarının evren-code → turanx-code geçişi."""
from __future__ import annotations

from pathlib import Path
from unittest import mock

from core import launchers
from core import platform_info as pi


def _info(tmp_path: Path, key: str = "linux") -> pi.PlatformInfo:
    home = tmp_path / "home"
    return pi.PlatformInfo(
        key=key, label="Linux Mint", arch="x86_64", native_arch="x64", is_64bit_os=True, home=home,
        config_dir=home / ".config" / "evren-code", cache_dir=home / ".cache" / "evren-code",
        install_dir=home / ".local" / "share" / "evren-code", claude_dirs=(),
    )


def _installed_app(info: pi.PlatformInfo):
    root = info.install_dir
    (root / ".venv" / "bin").mkdir(parents=True)
    (root / ".venv" / "bin" / "python").write_text("")
    (root / "main.py").write_text("")
    return mock.patch.object(launchers, "_app_root", return_value=root)


def test_old_launchers_move_to_the_new_name(tmp_path):
    info = _info(tmp_path)
    bin_dir = info.home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "evren-code").write_text(f"#!/bin/sh\nexec python {info.install_dir}/main.py \"$@\"\n")
    apps = info.home / ".local" / "share" / "applications"
    apps.mkdir(parents=True)
    (apps / "evren-code.desktop").write_text(f"[Desktop Entry]\nExec={bin_dir}/evren-code\n")
    desktop = info.home / "Masaüstü"
    desktop.mkdir()
    (desktop / "Evren Code.desktop").write_text(f"[Desktop Entry]\nName=Evren Code\nExec={bin_dir}/evren-code\n")
    (desktop / "Başka.desktop").write_text("[Desktop Entry]\nExec=firefox\n")

    with _installed_app(info), mock.patch.object(launchers, "_desktop_dir", return_value=desktop), \
         mock.patch("core.launchers.subprocess.run"):
        changes = launchers.migrate(info)
        assert changes
        assert launchers.migrate(info) == []  # İkinci açılışta değişiklik yok.

    new = (bin_dir / "turanx-code").read_text()
    assert str(info.install_dir / ".venv" / "bin" / "python") in new and "main.py" in new
    assert "turanx-code" in (bin_dir / "evren-code").read_text()
    assert (bin_dir / "turanx-code").stat().st_mode & 0o111
    entry = (apps / "turanx-code.desktop").read_text()
    assert "Name=TuranX Code" in entry and f"Exec={bin_dir}/turanx-code" in entry
    assert not (apps / "evren-code.desktop").exists()
    assert (desktop / "TuranX Code.desktop").is_file()
    assert not (desktop / "Evren Code.desktop").exists()
    assert (desktop / "Başka.desktop").exists()


def test_nothing_is_created_without_an_old_launcher_or_for_foreign_files(tmp_path):
    info = _info(tmp_path)
    with _installed_app(info):
        assert launchers.migrate(info) == []
        bin_dir = info.home / ".local" / "bin"
        bin_dir.mkdir(parents=True)
        (bin_dir / "evren-code").write_text("#!/bin/sh\necho başka bir program\n")
        assert launchers.migrate(info) == []
    assert not (bin_dir / "turanx-code").exists()


def test_macos_gets_command_but_no_desktop_entries(tmp_path):
    info = _info(tmp_path, "macos")
    bin_dir = info.home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "evren-code").write_text("#!/bin/sh\nexec python /x/EvrenCode/main.py\n")
    with _installed_app(info):
        launchers.migrate(info)
    assert (bin_dir / "turanx-code").is_file()
    assert not (info.home / ".local" / "share" / "applications").exists()
    assert launchers.migrate(_info(tmp_path, "windows")) == []
