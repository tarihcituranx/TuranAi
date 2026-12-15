"""Linux/macOS başlatıcılarının evren-code → turanx-code geçişi."""
from __future__ import annotations

import os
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
    (root / ".venv" / "bin").mkdir(parents=True, exist_ok=True)
    (root / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
    (root / "main.py").write_text("", encoding="utf-8")
    return mock.patch.object(launchers, "_app_root", return_value=root)


def test_old_launchers_move_to_the_new_name(tmp_path):
    info = _info(tmp_path)
    bin_dir = info.home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "evren-code").write_text(f"#!/bin/sh\nexec python {info.install_dir}/main.py \"$@\"\n", encoding="utf-8")
    apps = info.home / ".local" / "share" / "applications"
    apps.mkdir(parents=True)
    (apps / "evren-code.desktop").write_text(f"[Desktop Entry]\nExec={bin_dir}/evren-code\n", encoding="utf-8")
    desktop = info.home / "Masaüstü"
    desktop.mkdir()
    (desktop / "Evren Code.desktop").write_text(f"[Desktop Entry]\nName=Evren Code\nExec={bin_dir}/evren-code\n", encoding="utf-8")
    (desktop / "Başka.desktop").write_text("[Desktop Entry]\nExec=firefox\n", encoding="utf-8")

    with _installed_app(info), mock.patch.object(launchers, "_desktop_dir", return_value=desktop), \
         mock.patch("core.launchers.subprocess.run"):
        changes = launchers.migrate(info)
        assert changes
        assert launchers.migrate(info) == []  # İkinci açılışta değişiklik yok.

    new = (bin_dir / "turanx-code").read_text(encoding="utf-8")
    assert str(info.install_dir / ".venv" / "bin" / "python") in new and "main.py" in new
    assert "turanx-code" in (bin_dir / "evren-code").read_text(encoding="utf-8")
    if os.name != "nt":  # Windows'ta çalıştırma izni yoktur.
        assert (bin_dir / "turanx-code").stat().st_mode & 0o111
    entry = (apps / "turanx-code.desktop").read_text(encoding="utf-8")
    assert "Name=TuranX Code" in entry and f"Exec={bin_dir / 'turanx-code'}" in entry
    assert not (apps / "evren-code.desktop").exists()
    assert (desktop / "TuranX Code.desktop").is_file()
    assert not (desktop / "Evren Code.desktop").exists()
    assert (desktop / "Başka.desktop").exists()


def test_fresh_install_gets_command_and_menu_entry_but_no_desktop_icon(tmp_path):
    info = _info(tmp_path)
    desktop = info.home / "Desktop"
    desktop.mkdir(parents=True)
    with _installed_app(info), mock.patch.object(launchers, "_desktop_dir", return_value=desktop):
        assert launchers.migrate(info)
    bin_dir = info.home / ".local" / "bin"
    assert (bin_dir / "turanx-code").is_file()
    assert not (bin_dir / "evren-code").exists()
    assert (info.home / ".local" / "share" / "applications" / "turanx-code.desktop").is_file()
    assert list(desktop.iterdir()) == []


def test_foreign_files_with_the_same_names_are_left_alone(tmp_path):
    info = _info(tmp_path)
    bin_dir = info.home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    foreign = "#!/bin/sh\necho başka bir program\n"
    (bin_dir / "evren-code").write_text(foreign, encoding="utf-8")
    with _installed_app(info), mock.patch.object(launchers, "_desktop_dir", return_value=tmp_path / "yok"):
        launchers.migrate(info)
    assert (bin_dir / "evren-code").read_text(encoding="utf-8") == foreign
    (bin_dir / "turanx-code").write_text(foreign, encoding="utf-8")
    with _installed_app(info):
        assert launchers.migrate(info) == []
    assert (bin_dir / "turanx-code").read_text(encoding="utf-8") == foreign


def test_development_copy_creates_nothing(tmp_path):
    info = _info(tmp_path)
    with mock.patch.object(launchers, "_app_root", return_value=None):
        assert launchers.migrate(info) == []
    assert not (info.home / ".local").exists()


def test_macos_gets_command_but_no_desktop_entries(tmp_path):
    info = _info(tmp_path, "macos")
    bin_dir = info.home / ".local" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "evren-code").write_text("#!/bin/sh\nexec python /x/EvrenCode/main.py\n", encoding="utf-8")
    with _installed_app(info):
        launchers.migrate(info)
    assert (bin_dir / "turanx-code").is_file()
    assert not (info.home / ".local" / "share" / "applications").exists()
    assert launchers.migrate(_info(tmp_path, "windows")) == []
