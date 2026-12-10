"""Bir Git etiketinden sürüm dosyasını ve kaynak dağıtım paketini üretir."""
from __future__ import annotations

import argparse
import re
import subprocess
import zipfile
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    match = re.fullmatch(r"v((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))", args.tag)
    if not match:
        parser.error("vMAJOR.MINOR.PATCH biçiminde bir yayımlama etiketi gerekli.")

    root = Path(__file__).resolve().parent.parent
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode("utf-8").split("\0")
    (root / "VERSION").write_text(match[1] + "\n", encoding="ascii")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_DEFLATED) as package:
        for relative in filter(None, tracked):
            path = root / relative
            if path.is_file() and not path.is_symlink():
                package.write(path, f"evren-code/{relative}")


if __name__ == "__main__":
    main()
