"""Bir önceki yayından bu yana yapılan commit'lerden Türkçe sürüm notu üretir.

Kullanım: python scripts/release_notes.py [önceki-etiket] > notlar.md
Commit başlığındaki "TuranX Code vX.Y.Z:" öneki atılır, gövdedeki maddeler korunur,
Co-Authored-By satırları ve birleştirme commit'leri yazılmaz.
"""
from __future__ import annotations

import re
import subprocess
import sys

SEPARATOR = "\x1e"
FOOTER = ("\n---\n\nWindows paketi ve kaynak arşivi bu sürüm için otomatik derlenir. "
          "Kurulu TuranX Code yeni sürümü kendisi indirir; uygulamayı yeniden açtığınızda geçerli olur.\n")


def commits(previous: str | None) -> list[tuple[str, str]]:
    span = f"{previous}..HEAD" if previous else "-20"
    out = subprocess.run(["git", "log", "--no-merges", f"--format=%s%n%b{SEPARATOR}", span],
                         capture_output=True, text=True, check=True).stdout
    result = []
    for block in out.split(SEPARATOR):
        lines = block.strip().splitlines()
        if lines:
            result.append((lines[0], "\n".join(lines[1:])))
    return result


def format_notes(items: list[tuple[str, str]]) -> str:
    parts = ["## Bu sürümde neler değişti?\n"]
    for subject, body in items:
        title = re.sub(r"^TuranX Code v[\d.]+:\s*", "", subject).strip()
        title = title[:1].upper() + title[1:]
        parts.append(f"### {title}")
        kept = []
        for line in body.splitlines():
            text = line.rstrip()
            if re.match(r"(?i)co-authored-by:", text.strip()):
                continue
            # Maddelerin üstündeki kısa başlık satırları ("Kullanım özeti") kalın yazılır.
            if text and not text.startswith((" ", "-", "*")) and len(text) < 60 and not text.endswith((".", ":", ",")):
                text = f"**{text}**"
                if kept and kept[-1]:
                    kept.append("")
            kept.append(text)
        while kept and not kept[-1]:
            kept.pop()
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip("\n")
        if cleaned:
            parts.append(cleaned)
        parts.append("")
    if len(parts) == 1:
        parts.append("Küçük düzeltmeler.\n")
    return "\n".join(parts).rstrip() + "\n" + FOOTER


def main() -> int:
    previous = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else None
    sys.stdout.write(format_notes(commits(previous)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
