"""Claude Code sohbet kayıtlarını şifreli, taşınabilir arşive aktarır."""
from __future__ import annotations

import os
import stat
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path

import pyzipper


def _transcripts(root: Path) -> list[Path]:
    entries = []
    history = root / "history.jsonl"
    if history.is_file() and not history.is_symlink():
        entries.append(history)
    projects = root / "projects"
    if projects.is_dir() and not projects.is_symlink():
        entries.extend(sorted(p for p in projects.rglob("*.jsonl") if p.is_file() and not p.is_symlink()))
    return entries


def _add_transcript(archive: tarfile.TarFile, root: Path, path: Path) -> None:
    if not path.resolve(strict=True).is_relative_to(root):
        raise OSError("Sohbet kaydı yapılandırma klasörünün dışında.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise OSError("Sohbet kaydı normal bir dosya değil.")
        member = tarfile.TarInfo(path.relative_to(root).as_posix())
        member.mode = 0o600
        member.size = info.st_size
        member.mtime = int(info.st_mtime)
        archive.addfile(member, source)


def export_history(config_dir: Path, destination: Path, password: str) -> tuple[Path, int]:
    """Dosya adlarını da şifreli ZIP girdisi içinde saklar."""
    if not password:
        raise ValueError("Arşiv parolası gerekli.")
    root = config_dir.resolve()
    transcripts = _transcripts(root)
    if not transcripts:
        raise FileNotFoundError("Yerel Claude Code sohbet kaydı bulunamadı.")

    fd, draft_name = tempfile.mkstemp(prefix=".evren-sohbet-", suffix=".part", dir=destination)
    os.close(fd)
    draft = Path(draft_name)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = draft.stem.removeprefix(".evren-sohbet-")
    output = destination / f"evren-sohbetler-{timestamp}-{suffix}.zip"
    try:
        with pyzipper.AESZipFile(str(draft), "w", encryption=pyzipper.WZ_AES) as sealed:
            sealed.setpassword(password.encode("utf-8"))
            sealed.setencryption(pyzipper.WZ_AES, nbits=256)
            with sealed.open("sohbetler.tar.gz", "w", force_zip64=True) as stream:
                with tarfile.open(fileobj=stream, mode="w|gz", format=tarfile.PAX_FORMAT) as archive:
                    for entry in transcripts:
                        _add_transcript(archive, root, entry)
        draft.replace(output)
    except BaseException:
        draft.unlink(missing_ok=True)
        raise
    return output, len(transcripts)
