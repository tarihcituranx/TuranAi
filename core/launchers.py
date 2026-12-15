"""Linux ve macOS başlatıcıları: `turanx-code` komutu ve Linux uygulama menüsü kısayolu.

Kalıcı (git dışı) bir kurulumda her açılışta denetlenir: eksikse oluşturulur, değişmişse güncellenir.
Panel göstergesi veriyi bu komuttan alır. Eski adla (evren-code / Evren Code) kurulmuş başlatıcılar
yeni ada taşınır: eski komut silinmez, yeni komutu çağıran bir köprüye dönüşür. Başka bir programa
ait aynı adlı dosyalara dokunulmaz; masaüstüne yalnız eski simge varsa yenisi konur.
"""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

from .platform_info import APP_NAME, PlatformInfo, resource_path

COMMAND = "turanx-code"
LEGACY_COMMAND = "evren-code"
DESKTOP_ID = f"{COMMAND}.desktop"
LEGACY_DESKTOP_ID = f"{LEGACY_COMMAND}.desktop"
LEGACY_DESKTOP_NAMES = ("Evren Code.desktop", "EvrenCode.desktop", LEGACY_DESKTOP_ID)
_MARK = "# turanx-code-launcher"


def _bin_dir(info: PlatformInfo) -> Path:
    return info.home / ".local" / "bin"


def _app_root(info: PlatformInfo) -> Path | None:
    """Başlatıcının çalıştıracağı kalıcı uygulama klasörü; geliştirme kopyasında None."""
    if getattr(sys, "frozen", False) or resource_path(".git").exists():
        return None
    root = resource_path("main.py").parent.resolve()
    versions = (info.install_dir / "versions" / "source").resolve()
    if root.parent == versions:
        # Güncellemeyle gelen sürüm klasörleri silinebilir; başlatıcı kalıcı kuruluma bağlanır.
        root = info.install_dir.resolve()
    return root if (root / "main.py").is_file() else None


def _write_if_changed(path: Path, text: str, mode: int) -> bool:
    if path.is_file() and not path.is_symlink() and path.read_text(encoding="utf-8", errors="replace") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp")
    temp.write_text(text, encoding="utf-8")
    temp.chmod(mode)
    os.replace(temp, path)
    return True


def _is_ours(path: Path) -> bool:
    """Dosya bu uygulamanın başlatıcısı mı? Başka bir programın aynı adlı dosyasına dokunulmaz."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return _MARK in text or "evren-code" in text or ("main.py" in text and "EvrenCode" in text)


def _desktop_dir(info: PlatformInfo) -> Path:
    try:
        out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip()
        if out and Path(out) != info.home and Path(out).is_dir():
            return Path(out)
    except (OSError, subprocess.SubprocessError):
        pass
    return info.home / "Desktop"


def _desktop_entry(command: Path, icon: Path) -> str:
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=EVREN Platformu için yapay zekâ kod asistanları (Claude Code, Codex CLI, OpenCode)\n"
        f"Exec={command}\n"
        f"Icon={icon}\n"
        "Terminal=false\n"
        "Categories=Development;\n"
        f"StartupWMClass={APP_NAME}\n"
    )


def migrate(info: PlatformInfo) -> list[str]:
    """Başlatıcıları hazırlar ve eski adlıları taşır; yapılan değişiklikleri kısa açıklamalarla döndürür."""
    if info.key not in {"linux", "macos"}:
        return []
    bin_dir = _bin_dir(info)
    legacy = bin_dir / LEGACY_COMMAND
    command = bin_dir / COMMAND
    if command.exists() and not _is_ours(command):
        return []  # Aynı adı başka bir program kullanıyor.
    root = _app_root(info)
    if root is None:
        return []
    changes: list[str] = []
    python = root / ".venv" / "bin" / "python"
    python = python if python.is_file() else Path(sys.executable)

    launcher = f"#!/bin/sh\n{_MARK}\nexec {shlex.quote(str(python))} {shlex.quote(str(root / 'main.py'))} \"$@\"\n"
    if _write_if_changed(command, launcher, 0o755):
        changes.append(f"{command} oluşturuldu")
    bridge = f"#!/bin/sh\n{_MARK}\n# Eski ad; {COMMAND} komutuna yönlendirir.\nexec {shlex.quote(str(command))} \"$@\"\n"
    if legacy.is_file() and _is_ours(legacy) and _write_if_changed(legacy, bridge, 0o755):
        changes.append(f"{legacy} yeni komuta yönlendirildi")

    if info.key != "linux":
        return changes
    icon = root / "assets" / "evren-256.png"
    entry = _desktop_entry(command, icon)
    applications = info.home / ".local" / "share" / "applications"
    if _write_if_changed(applications / DESKTOP_ID, entry, 0o644):
        changes.append(f"{applications / DESKTOP_ID} oluşturuldu")
    old_entry = applications / LEGACY_DESKTOP_ID
    if old_entry.is_file() and _is_ours(old_entry):
        old_entry.unlink()
        changes.append(f"{old_entry} kaldırıldı")

    desktop = _desktop_dir(info)
    old_shortcuts = [desktop / name for name in LEGACY_DESKTOP_NAMES if (desktop / name).is_file() and _is_ours(desktop / name)]
    if old_shortcuts:
        shortcut = desktop / f"{APP_NAME}.desktop"
        if _write_if_changed(shortcut, entry, 0o755):
            changes.append(f"{shortcut} oluşturuldu")
            try:
                # Nemo ve Nautilus, güvenilir işaretlenmemiş masaüstü dosyasını çalıştırmaz.
                subprocess.run(["gio", "set", str(shortcut), "metadata::trusted", "true"],
                               capture_output=True, timeout=5)
            except (OSError, subprocess.SubprocessError):
                pass
        for old in old_shortcuts:
            old.unlink()
            changes.append(f"{old} kaldırıldı")
    return changes
