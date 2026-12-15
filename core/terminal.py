"""Linux'ta bir komutu yeni terminal penceresinde açar."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

# Her terminal "komutun geri kalanı şu" anlamına gelen kendi bayrağını kullanır.
LINUX_TERMINALS: tuple[tuple[str, str], ...] = (
    ("gnome-terminal", "--"),
    ("kgx", "--"),
    ("konsole", "-e"),
    ("xfce4-terminal", "-x"),
    ("x-terminal-emulator", "-e"),
    ("xterm", "-e"),
)


def open_bash_line(line: str, workdir: Path) -> None:
    """`bash -lc <line>` komutunu bulunan ilk terminalde açar."""
    for program, flag in LINUX_TERMINALS:
        if shutil.which(program):
            subprocess.Popen([program, flag, "bash", "-lc", line], cwd=str(workdir))
            return
    raise RuntimeError("Sistemde açılabilir bir terminal programı bulunamadı.")
