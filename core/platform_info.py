"""İşletim sistemi, gerçek mimari (WOW64 dahil) ve araç yolu tespiti."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "TuranX Code"
# Klasör adı: ayarlar, anahtar ve sürümler bu adla durduğu için korunur.
EXE_STEM = "EvrenCode"
# Windows uygulama dosyasının adı (v2.9.0 öncesinde EvrenCode.exe idi).
EXE_NAME = "TuranXCode"


@dataclass(frozen=True)
class PlatformInfo:
    key: str                        # "windows" | "macos" | "linux"
    label: str                      # Kullanıcıya gösterilen işletim sistemi adı
    arch: str                       # Ham mimari etiketi
    native_arch: str                # "x64" | "arm64" | "x86"
    is_64bit_os: bool               # İşletim sistemi 64-bit mi?
    home: Path
    config_dir: Path                # settings.json, read_key.ps1, key.dpapi burada
    cache_dir: Path
    install_dir: Path               # TuranXCode.exe kalıcı kopya dizini
    claude_dirs: tuple[Path, ...]   # claude ikilisinin bulunabileceği ek dizinler
    powershell_exe: Path | None = None
    system_build: str = ""

    @property
    def claude_exe_name(self) -> str:
        return "claude.exe" if self.key == "windows" else "claude"

    @property
    def installed_exe(self) -> Path:
        return self.install_dir / (f"{EXE_NAME}.exe" if self.key == "windows" else "evren-code")

    @property
    def legacy_installed_exe(self) -> Path | None:
        """Eski adla (EvrenCode.exe) kurulmuş Windows kopyası; geçişte kaldırılır."""
        return self.install_dir / f"{EXE_STEM}.exe" if self.key == "windows" else None

    @property
    def claude_platform(self) -> str | None:
        if not self.is_64bit_os:
            return None
        prefix = {"windows": "win32", "macos": "darwin", "linux": "linux"}.get(self.key)
        if not prefix or self.native_arch not in ("x64", "arm64"):
            return None
        return f"{prefix}-{self.native_arch}"


def _normalize_arch(raw_proc: str, wow64_proc: str, machine: str) -> tuple[str, bool]:
    candidates = " ".join(filter(None, [wow64_proc, raw_proc, machine])).upper()
    if any(tok in candidates for tok in ("ARM64", "AARCH64")):
        return "arm64", True
    if any(tok in candidates for tok in ("AMD64", "X86_64", "X64", "EM64T")):
        return "x64", True
    if any(tok in candidates for tok in ("X86", "I386", "I686")):
        return "x86", False
    is_64 = sys.maxsize > 2**32
    return ("x64" if is_64 else "x86"), is_64


def _resolve_windows_powershell(sysroot: Path, is_wow64: bool) -> Path:
    if is_wow64:
        sysnative = sysroot / "Sysnative" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if sysnative.is_file():
            return sysnative
    sys32 = sysroot / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if sys32.is_file():
        return sys32
    found = shutil.which("powershell.exe") or shutil.which("powershell")
    return Path(found) if found else Path("powershell.exe")


def detect() -> PlatformInfo:
    home = Path.home()
    system = platform.system()
    machine = platform.machine() or "?"

    if system == "Windows":
        raw_proc = os.environ.get("PROCESSOR_ARCHITECTURE", "")
        wow64_proc = os.environ.get("PROCESSOR_ARCHITEW6432", "")
        native_arch, is_64 = _normalize_arch(raw_proc, wow64_proc, machine)
        arch_display = wow64_proc or raw_proc or machine
        appdata = Path(os.environ.get("APPDATA") or (home / "AppData" / "Roaming"))
        local = Path(os.environ.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        sysroot = Path(os.environ.get("SystemRoot") or os.environ.get("WINDIR") or "C:/Windows")
        ps_exe = _resolve_windows_powershell(sysroot, bool(wow64_proc))
        return PlatformInfo(
            key="windows",
            label=f"Windows {platform.release()}",
            arch=arch_display,
            native_arch=native_arch,
            is_64bit_os=is_64,
            home=home,
            config_dir=appdata / EXE_STEM,
            cache_dir=local / EXE_STEM / "cache",
            install_dir=local / "Programs" / EXE_STEM,
            claude_dirs=(
                home / ".local" / "bin",
                local / "Programs" / "claude",
                appdata / "npm",
            ),
            powershell_exe=ps_exe,
            system_build=platform.version(),
        )

    if system == "Darwin":
        native_arch, is_64 = _normalize_arch("", "", machine)
        return PlatformInfo(
            key="macos",
            label=f"macOS {platform.mac_ver()[0]}".strip(),
            arch=machine,
            native_arch=native_arch,
            is_64bit_os=is_64,
            home=home,
            config_dir=home / "Library" / "Application Support" / EXE_STEM,
            cache_dir=home / "Library" / "Caches" / EXE_STEM,
            install_dir=home / "Library" / "Application Support" / EXE_STEM / "bin",
            claude_dirs=(
                home / ".local" / "bin",
                Path("/opt/homebrew/bin"),
                Path("/usr/local/bin"),
            ),
            system_build=platform.release(),
        )

    native_arch, is_64 = _normalize_arch("", "", machine)
    xdg_cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (home / ".config"))
    xdg_cache = Path(os.environ.get("XDG_CACHE_HOME") or (home / ".cache"))
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    label = system or "Linux"
    if system == "Linux":
        try:
            release = platform.freedesktop_os_release()
            label = release.get("PRETTY_NAME") or release.get("NAME") or label
        except (AttributeError, OSError):
            pass
    return PlatformInfo(
        key="linux",
        label=label,
        arch=machine,
        native_arch=native_arch,
        is_64bit_os=is_64,
        home=home,
        config_dir=xdg_cfg / "evren-code",
        cache_dir=xdg_cache / "evren-code",
        install_dir=xdg_data / "evren-code",
        claude_dirs=(
            home / ".local" / "bin",
            Path("/usr/local/bin"),
        ),
        system_build=platform.release(),
    )


def resource_path(rel: str) -> Path:
    """PyInstaller paketinin içindeki (_MEIPASS) ya da kaynak klasördeki dosya."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel


def no_window_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def try_file_lock(file, platform: str) -> bool:
    if platform == "windows":
        import msvcrt

        if os.fstat(file.fileno()).st_size == 0:
            file.write(b" ")
            file.flush()
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
    else:
        import fcntl

        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
    return True


def find_claude(info: PlatformInfo) -> Path | None:
    for d in info.claude_dirs:
        p = d / info.claude_exe_name
        if p.is_file():
            return p
    names = ("claude.exe", "claude.cmd") if info.key == "windows" else ("claude",)
    for name in names:
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def find_git_bash(info: PlatformInfo) -> Path | None:
    """Windows'ta geçerli Git Bash (bash.exe) yolunu bulur."""
    if info.key != "windows":
        found = shutil.which("bash")
        return Path(found) if found else None

    env_override = os.environ.get("CLAUDE_CODE_GIT_BASH_PATH", "").strip()
    if env_override:
        p = Path(env_override)
        if p.name.lower() in ("bash.exe", "sh.exe") and p.is_file():
            return p

    local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
    pf = Path(os.environ.get("ProgramFiles") or "C:/Program Files")
    pf86 = Path(os.environ.get("ProgramFiles(x86)") or "C:/Program Files (x86)")
    candidates = [
        pf / "Git" / "bin" / "bash.exe",
        pf / "Git" / "usr" / "bin" / "bash.exe",
        local / "Programs" / "Git" / "bin" / "bash.exe",
        pf86 / "Git" / "bin" / "bash.exe",
    ]
    git_bin = shutil.which("git.exe") or shutil.which("git")
    if git_bin:
        gp = Path(git_bin).resolve()
        # Örn. C:\Program Files\Git\cmd\git.exe -> C:\Program Files\Git\bin\bash.exe
        candidates.append(gp.parent.parent / "bin" / "bash.exe")

    for c in candidates:
        if c.is_file():
            return c
    return None


def is_windows_store_stub(exe_path: Path) -> bool:
    norm = str(exe_path).replace("/", "\\").lower()
    return "\\microsoft\\windowsapps\\" in norm


def find_working_python(info: PlatformInfo) -> tuple[Path | None, str | None]:
    """Microsoft Store sahte kısayolunu eleyerek gerçek çalışır Python 3 yorumlayıcısını bulur."""
    names = ("python.exe", "py.exe", "python3.exe") if info.key == "windows" else ("python3", "python")
    candidates: list[Path] = []

    if not getattr(sys, "frozen", False) and sys.executable:
        candidates.append(Path(sys.executable))

    for name in names:
        w = shutil.which(name)
        if w:
            candidates.append(Path(w))

    if info.key == "windows":
        local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
        py_root = local / "Programs" / "Python"
        if py_root.is_dir():
            for child in sorted(py_root.glob("Python3*"), reverse=True):
                candidates.append(child / "python.exe")

    seen: set[str] = set()
    for cand in candidates:
        key = str(cand).lower()
        if key in seen or not cand.is_file():
            continue
        seen.add(key)
        if info.key == "windows" and is_windows_store_stub(cand):
            continue
        args = [str(cand)]
        if cand.name.lower() == "py.exe":
            args.append("-3")
        args += ["-c", "import platform,sys; assert sys.version_info>=(3,9); print(platform.python_version())"]
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=8,
                creationflags=no_window_flags() if info.key == "windows" else 0,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return cand, proc.stdout.strip().splitlines()[-1]
        except OSError:
            continue
        except subprocess.SubprocessError:
            continue
    return None, None
