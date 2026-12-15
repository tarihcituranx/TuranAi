"""GitHub sürümlerini doğrular ve sonraki açılış için ayrı bir dizine kurar."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from contextlib import ExitStack, contextmanager
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from .platform_info import PlatformInfo, no_window_flags, resource_path, try_file_lock

REPOSITORY = "tarihcituranx/TuranAi"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
_VERSION = re.compile(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
_ASSET_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
_SOURCE_ASSET = "evren-code-source.zip"
_WINDOWS_ASSET = "TuranXCode-windows-x64.exe"
# Eski sürümlerin güncelleyicisi bu adı arar; yayımlarda ikinci kopya olarak durur.
_LEGACY_WINDOWS_ASSET = "EvrenCode-windows-x64.exe"
# Uygulama, tepsi simgesi ya da panel açıkken yeni sürüm bu aralıkla kendiliğinden denetlenir.
_CHECK_INTERVAL = 3 * 60 * 60
_RETRY_INTERVAL = 30 * 60
_LOG = logging.getLogger(__name__)


def _version_parts(value: str) -> tuple[int, ...]:
    match = _VERSION.fullmatch(value)
    if not match:
        raise ValueError("Sürüm numarası geçersiz.")
    return tuple(map(int, match.groups()))


def installed_version() -> str:
    return resource_path("VERSION").read_text(encoding="utf-8").strip()


@dataclass(frozen=True)
class Release:
    version: str
    asset_url: str | None = None
    asset_name: str | None = None
    sha256: str | None = None
    size: int = 0


class _GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts: set[str]) -> None:
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        if parsed.scheme != "https" or parsed.netloc not in self.hosts:
            raise ValueError("Güncelleme GitHub dışında bir adrese yönlendirildi.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def latest_release(asset_name: str, current_version: str) -> Release | None:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "TuranXCode-Updater"},
    )
    opener = urllib.request.build_opener(_GitHubRedirect({"api.github.com"}))
    try:
        with opener.open(request, timeout=10) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = data["tag_name"]
    version_parts = _version_parts(tag)
    if version_parts <= _version_parts(current_version):
        return None
    version = ".".join(map(str, version_parts))
    expected_url = f"{RELEASES}/download/{tag}/{asset_name}"
    for asset in data.get("assets", []):
        digest = asset.get("digest") or ""
        size = asset.get("size")
        if (asset.get("name") == asset_name and asset.get("browser_download_url") == expected_url
                and re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest)
                and type(size) is int and 0 < size <= 128 * 1024 * 1024):
            return Release(version, expected_url, asset_name, digest[7:].lower(), size)
    return Release(version)


def _download_release(release: Release, target: Path) -> None:
    opener = urllib.request.build_opener(_GitHubRedirect(_ASSET_HOSTS))
    digest = hashlib.sha256()
    received = 0
    deadline = time.monotonic() + 180
    with opener.open(release.asset_url, timeout=25) as response, target.open("xb") as file:
        while chunk := response.read1(256 * 1024):
            received += len(chunk)
            if received > release.size or time.monotonic() > deadline:
                raise ValueError("Güncelleme paketi indirilemedi.")
            digest.update(chunk)
            file.write(chunk)
    if received != release.size or digest.hexdigest() != release.sha256:
        raise ValueError("Güncelleme paketi doğrulanamadı.")


def _unpack_source(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as package:
        entries = package.infolist()
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 256 * 1024 * 1024:
            raise ValueError("Kaynak paketi çok büyük.")
        seen = set()
        for entry in entries:
            parts = PurePosixPath(entry.filename).parts
            mode = entry.external_attr >> 16
            if (not parts or parts[0] != "evren-code" or stat.S_ISLNK(mode)
                    or any(part.startswith(".") or part.endswith((" ", "."))
                           or any(char in part for char in '\\:<>|"?*')
                           or PureWindowsPath(part).is_reserved() for part in parts)):
                raise ValueError("Kaynak paketinde geçersiz dosya yolu.")
            path = target.joinpath(*parts[1:])
            key = path.relative_to(target).as_posix().casefold()
            if key in seen:
                raise ValueError("Kaynak paketinde yinelenen dosya yolu.")
            seen.add(key)
            if entry.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with package.open(entry) as source, path.open("xb") as output:
                    shutil.copyfileobj(source, output)
                path.chmod(0o755 if mode & stat.S_IXUSR else 0o644)


def _asset_name(info: PlatformInfo) -> str | None:
    if getattr(sys, "frozen", False):
        return _WINDOWS_ASSET if info.key == "windows" and info.native_arch == "x64" else None
    if resource_path(".git").exists():
        return None
    return _SOURCE_ASSET


def _versions_dir(info: PlatformInfo, asset: str) -> Path:
    return info.install_dir / "versions" / ("windows-x64" if asset == _WINDOWS_ASSET else "source")


def _entrypoint(directory: Path, asset: str) -> Path:
    if asset != _WINDOWS_ASSET:
        return directory / "main.py"
    current, legacy = directory / _WINDOWS_ASSET, directory / _LEGACY_WINDOWS_ASSET
    # Eski güncelleyicinin indirdiği sürüm klasörleri eski dosya adını taşır.
    return legacy if not current.exists() and legacy.is_file() else current


def _prepared_version(versions: Path, asset: str) -> tuple[str, Path] | None:
    if not versions.is_dir():
        return None
    prepared = [
        (path.name, _entrypoint(path, asset))
        for path in versions.iterdir()
        if _VERSION.fullmatch(path.name) and not path.name.startswith("v") and _entrypoint(path, asset).is_file()
    ]
    return max(prepared, key=lambda item: _version_parts(item[0]), default=None)


def _command(entry: Path, args: list[str]) -> list[str]:
    command = [str(entry), *args]
    return [sys.executable, *command] if entry.suffix == ".py" else command


@contextmanager
def _usage_lock(versions: Path, info: PlatformInfo):
    with (versions / "usage.lock").open("a+b") as lock:
        deadline = time.monotonic() + 2
        while not try_file_lock(lock, info.key):
            if time.monotonic() >= deadline:
                raise TimeoutError("Sürüm kullanım kilidi alınamadı.")
            time.sleep(0.025)
        yield


@contextmanager
def _lease(versions: Path, version: str, info: PlatformInfo):
    # The caller enters the lease under usage.lock before releasing that lock.
    folder = versions / ".leases" / version
    folder.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, "w+b") as lease:
            if not try_file_lock(lease, info.key):
                raise OSError("Kullanım kaydı kilitlenemedi.")
            yield
    finally:
        try:
            Path(name).unlink(missing_ok=True)
        except OSError:
            pass  # The next cleanup removes unlocked records.


@contextmanager
def running_version(info: PlatformInfo):
    asset = _asset_name(info)
    if not asset:
        yield
        return
    versions = _versions_dir(info, asset)
    directory = (Path(sys.executable).parent if asset == _WINDOWS_ASSET
                 else resource_path("main.py").parent).resolve()
    if directory.parent != versions.resolve():
        yield
        return
    with ExitStack() as stack:
        with _usage_lock(versions, info):
            stack.enter_context(_lease(versions, directory.name, info))
        yield


def launch_prepared(info: PlatformInfo, args: list[str]) -> int | None:
    asset = _asset_name(info)
    if not asset:
        return None
    versions = _versions_dir(info, asset)
    if not versions.is_dir():
        return None
    try:
        with ExitStack() as stack:
            with _usage_lock(versions, info):
                prepared = _prepared_version(versions, asset)
                if not prepared or _version_parts(prepared[0]) <= _version_parts(installed_version()):
                    return None
                version, entry = prepared
                stack.enter_context(_lease(versions, version, info))
            env = {**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}
            return subprocess.call(_command(entry, args), env=env)
    except OSError:
        _LOG.warning("Hazırlanan TuranX Code sürümü başlatılamadı.", exc_info=True)
        return None


def _prune_versions(versions: Path, asset: str, info: PlatformInfo) -> None:
    with tempfile.TemporaryDirectory(prefix=".retired-", dir=versions, ignore_cleanup_errors=True) as retired:
        with _usage_lock(versions, info):
            newest = _prepared_version(versions, asset)
            if not newest:
                return
            for directory in versions.iterdir():
                version = directory.name
                if (not _VERSION.fullmatch(version) or version.startswith("v")
                        or _version_parts(version) >= _version_parts(newest[0])):
                    continue
                leases = versions / ".leases" / version
                active = False
                if leases.is_dir():
                    for path in leases.iterdir():
                        try:
                            with path.open("r+b") as lease:
                                if not try_file_lock(lease, info.key):
                                    active = True
                                    continue
                            path.unlink(missing_ok=True)
                        except FileNotFoundError:
                            continue
                        except OSError:
                            active = True
                if not active:
                    try:
                        directory.rename(Path(retired) / version)
                        if leases.is_dir():
                            leases.rmdir()
                    except OSError:
                        # Windows can still have an executable open during process shutdown.
                        continue


def _prepare_source(stage: Path, release: Release, info: PlatformInfo) -> None:
    requirements = stage / "requirements.txt"
    if (stage / "VERSION").read_text(encoding="utf-8").strip() != release.version:
        raise ValueError("Paketin sürüm numarası eşleşmedi.")
    dependencies = stage / ".dependencies"
    if requirements.read_bytes() != resource_path("requirements.txt").read_bytes():
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
             "--target", str(dependencies), "-r", str(requirements)],
            cwd=stage, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=True, timeout=300, creationflags=no_window_flags() if info.key == "windows" else 0,
        )
    elif resource_path(".dependencies").is_dir():
        shutil.copytree(resource_path(".dependencies"), dependencies)


def _prepare_release(info: PlatformInfo, release: Release, versions: Path, asset: str) -> None:
    with tempfile.TemporaryDirectory(prefix=".stage-", dir=versions) as temp:
        stage = Path(temp) / "app"
        stage.mkdir()
        entry = _entrypoint(stage, asset)
        if asset == _WINDOWS_ASSET:
            _download_release(release, entry)
        else:
            package = Path(temp) / "source.zip"
            _download_release(release, package)
            _unpack_source(package, stage)
            _prepare_source(stage, release, info)
        subprocess.run(
            _command(entry, ["--update-probe", release.version]),
            cwd=stage, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"},
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            check=True, timeout=60, creationflags=no_window_flags() if info.key == "windows" else 0,
        )
        stage.rename(versions / release.version)


def _desktop_notice(info: PlatformInfo, message: str) -> None:
    title = "TuranX Code"
    if info.key == "windows" and info.powershell_exe:
        script = """
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$icon = New-Object System.Windows.Forms.NotifyIcon
try {
    $icon.Icon = [System.Drawing.SystemIcons]::Information
    $icon.Visible = $true
    $icon.ShowBalloonTip(5000, 'TuranX Code', $env:EVREN_UPDATE_MESSAGE, [System.Windows.Forms.ToolTipIcon]::Info)
    Start-Sleep -Seconds 8
} finally {
    $icon.Dispose()
}
"""
        command = [str(info.powershell_exe), "-NoProfile", "-NonInteractive", "-Command", script]
    elif info.key == "macos":
        command = ["osascript", "-e", "on run argv", "-e",
                   'display notification (item 1 of argv) with title "TuranX Code"', "-e", "end run", message]
    else:
        command = ["notify-send", "--app-name", title, "--icon", str(resource_path("assets/evren-48.png")), title, message]
    try:
        subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "EVREN_UPDATE_MESSAGE": message},
            creationflags=no_window_flags() if info.key == "windows" else 0,
        )
    except OSError:
        _LOG.debug("Masaüstü bildirimi gösterilemedi.", exc_info=True)


def _seconds_until_check(versions: Path) -> float:
    try:
        return max(0.0, float((versions / "next-check").read_text(encoding="ascii")) - time.time())
    except (OSError, ValueError):
        return 0.0


def launch_background_check(info: PlatformInfo) -> None:
    asset = _asset_name(info)
    if not asset or _seconds_until_check(_versions_dir(info, asset)):
        return
    try:
        subprocess.Popen(
            _command(resource_path("main.py"), ["--check-update"]),
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        _LOG.debug("Panelden güncelleme denetimi başlatılamadı.", exc_info=True)


class AutomaticUpdater:
    def __init__(self, info: PlatformInfo, notify: Callable[[str], None] | None = None) -> None:
        self.info = info
        self.asset = _asset_name(info)
        self._notify = notify or (lambda message: _desktop_notice(info, message))
        self._status = {"status": "waiting" if self.asset else "disabled"}
        self._wake = threading.Event()
        self._stopped = threading.Event()

    @property
    def status(self) -> dict:
        return self._status

    def start(self) -> None:
        if self.asset:
            threading.Thread(target=self._run, name="evren-auto-update", daemon=False).start()

    def stop(self) -> None:
        self._stopped.set()
        self._wake.set()

    def check_now(self) -> dict:
        if self.asset and self.status["status"] not in {"checking", "installing"}:
            self._wake.set()
        return self.status

    def _run(self) -> None:
        force = False
        while not self._stopped.is_set():
            delay = self.check_once(force=force)
            if self._stopped.is_set():
                return
            force = self._wake.wait(delay)
            self._wake.clear()

    def check_once(self, *, force: bool = False) -> float:
        if not self.asset:
            return _CHECK_INTERVAL
        versions = _versions_dir(self.info, self.asset)
        try:
            versions.mkdir(parents=True, exist_ok=True)
            with (versions / "update.lock").open("a+b") as lock:
                if not try_file_lock(lock, self.info.key):
                    return 60
                _prune_versions(versions, self.asset, self.info)
                # A different application window or the panel can own the scheduled check.
                if not force and (delay := _seconds_until_check(versions)):
                    pending = self._pending(versions)
                    if pending:
                        self._status = {"status": "ready", "version": pending[0]}
                    elif self.status["status"] == "waiting":
                        self._status = {"status": "scheduled"}
                    return delay
                try:
                    self._check(versions)
                except (OSError, ValueError, TypeError, KeyError, RuntimeError, zipfile.BadZipFile,
                        subprocess.SubprocessError):
                    _LOG.warning("Otomatik TuranX Code güncellemesi tamamlanamadı.", exc_info=True)
                    pending = self._pending(versions)
                    self._status = {"status": "ready", "version": pending[0]} if pending else {"status": "error"}
                    delay = _RETRY_INTERVAL
                else:
                    delay = _RETRY_INTERVAL if self.status["status"] == "unavailable" else _CHECK_INTERVAL
                (versions / "next-check").write_text(str(time.time() + delay), encoding="ascii")
                return delay
        except OSError:
            _LOG.warning("Güncelleme klasörü kullanılamadı.", exc_info=True)
            self._status = {"status": "error"}
            return _RETRY_INTERVAL

    def _pending(self, versions: Path) -> tuple[str, Path] | None:
        pending = _prepared_version(versions, self.asset)
        if pending and _version_parts(pending[0]) > _version_parts(installed_version()):
            return pending
        return None

    def _notice(self, message: str) -> None:
        try:
            self._notify(message)
        except Exception:
            _LOG.debug("Masaüstü bildirimi gösterilemedi.", exc_info=True)

    def _check(self, versions: Path) -> None:
        for pattern in (".stage-*", ".retired-*"):
            for stage in versions.glob(pattern):
                if stage.is_dir() and not stage.is_symlink():
                    shutil.rmtree(stage, ignore_errors=True)
        pending = self._pending(versions)
        self._status = {"status": "checking"}
        release = latest_release(self.asset, pending[0] if pending else installed_version())
        if release and release.sha256:
            self._status = {"status": "installing", "version": release.version}
            announced = versions / "announced"
            if not announced.exists() or announced.read_text(encoding="ascii") != release.version:
                announced.write_text(release.version, encoding="ascii")
                self._notice(f"v{release.version} bulundu. İndirme ve kurulum arka planda başladı.")
            _prepare_release(self.info, release, versions, self.asset)
            pending = (release.version, _entrypoint(versions / release.version, self.asset))
            self._notice(f"v{release.version} kuruldu. TuranX Code’u yeniden açınca yeni sürüm devreye girecek.")
            _prune_versions(versions, self.asset, self.info)
        if pending:
            self._status = {"status": "ready", "version": pending[0]}
        elif release:
            self._status = {"status": "unavailable", "version": release.version}
        else:
            self._status = {"status": "current"}
