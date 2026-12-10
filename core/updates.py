"""Resmî TuranAi yayımlarını denetler ve doğrulanmış güncelleme paketini indirir."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .platform_info import PlatformInfo, resource_path

REPOSITORY = "tarihcituranx/TuranAi"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
_VERSION = re.compile(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
_ASSET_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}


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


def latest_release(info: PlatformInfo) -> Release | None:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORY}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "EvrenCode-Updater"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    tag = data["tag_name"]
    version_parts = _version_parts(tag)
    version = ".".join(map(str, version_parts))
    if data.get("draft") or data.get("prerelease") or version_parts <= _version_parts(installed_version()):
        return None
    names = ["evren-code-source.zip"]
    if info.key == "windows" and info.native_arch == "x64":
        names.insert(0, "EvrenCode-windows-x64.exe")
    for name in names:
        for asset in data.get("assets", []):
            digest = asset.get("digest") or ""
            expected_url = f"{RELEASES}/download/{tag}/{name}"
            size = asset.get("size")
            if (asset.get("name") == name and asset.get("browser_download_url") == expected_url
                    and re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest) and isinstance(size, int) and size > 0):
                return Release(version, expected_url, name, digest[7:].lower(), size)
    return Release(version)


class _GitHubAssetRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlsplit(newurl)
        if parsed.scheme != "https" or parsed.netloc not in _ASSET_HOSTS:
            raise ValueError("Paket GitHub dışında bir adrese yönlendirildi.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_release(info: PlatformInfo, directory: Path) -> Path:
    release = latest_release(info)
    if not release or not release.asset_url or not release.asset_name or not release.sha256:
        raise ValueError("Doğrulanabilir güncelleme paketi bulunamadı.")
    opener = urllib.request.build_opener(_GitHubAssetRedirect())
    digest = hashlib.sha256()
    received = 0
    fd, temp_name = tempfile.mkstemp(prefix=".evren-code-", suffix=".part", dir=directory)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as file, opener.open(release.asset_url, timeout=30) as response:
            while chunk := response.read(256 * 1024):
                received += len(chunk)
                if received > release.size:
                    raise ValueError("Güncelleme paket boyutu eşleşmedi.")
                digest.update(chunk)
                file.write(chunk)
        if received != release.size or digest.hexdigest() != release.sha256:
            raise ValueError("Güncelleme paketi doğrulanamadı.")
        filename = Path(release.asset_name)
        target = directory / f"{filename.stem}-{release.version}{filename.suffix}"
        for index in range(100):
            if index:
                target = directory / f"{filename.stem}-{release.version}-{index}{filename.suffix}"
            try:
                with target.open("xb"):
                    pass
            except FileExistsError:
                continue
            try:
                temp.replace(target)
            except OSError:
                target.unlink(missing_ok=True)
                raise
            return target
        raise OSError("Güncelleme için kullanılabilir dosya adı bulunamadı.")
    finally:
        temp.unlink(missing_ok=True)
