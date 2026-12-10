#!/usr/bin/env python3
"""EVREN resmi OpenAPI şemasını indirir, snapshot ile karşılaştırır ve
değişiklik varsa Claude headless ile skill'i günceller.

Platformdan bağımsızdır: Linux, macOS ve Windows'ta aynı şekilde çalışır.
Aylık cron/scheduled task için tasarlandı; elle de çalıştırılabilir.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = SKILL_DIR / "docs"
LATEST = DOCS_DIR / "openapi.latest.json"
SNAPSHOT = DOCS_DIR / "openapi.snapshot.json"
VERSION_FILE = DOCS_DIR / "claude-version.txt"
LOG = DOCS_DIR / "refresh.log"
SCHEMA_URL = "https://evren-llmapi.ssyz.org.tr/openapi.json"


def log(msg: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line)
    try:
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def fetch(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = resp.read()
    json.loads(data.decode("utf-8"))  # geçerlilik kontrolü
    dest.write_bytes(data)


def methods(spec: dict) -> dict:
    return {
        path: sorted(
            m.upper()
            for m in ops
            if m in ("get", "post", "put", "delete", "patch")
        )
        for path, ops in spec.get("paths", {}).items()
    }


def schemas(spec: dict) -> dict:
    return spec.get("components", {}).get("schemas", {})


def diff_specs(old: dict, new: dict) -> list[str]:
    om, nm = methods(old), methods(new)
    os_, ns = schemas(old), schemas(new)
    parts: list[str] = []

    def block(title: str, items: list[str]) -> None:
        if items:
            parts.append("## " + title + "\n" + "\n".join(items))

    block("Yeni uç noktalar", [f"- `{p}` ({', '.join(nm[p])})" for p in sorted(set(nm) - set(om))])
    block("Kaldırılan uç noktalar", [f"- `{p}`" for p in sorted(set(om) - set(nm))])
    block(
        "Metodu değişen uç noktalar",
        [f"- `{p}`: {', '.join(om[p])} -> {', '.join(nm[p])}" for p in sorted(set(om) & set(nm)) if om[p] != nm[p]],
    )
    block("Yeni şemalar", [f"- `{s}`" for s in sorted(set(ns) - set(os_))])
    block("Kaldırılan şemalar", [f"- `{s}`" for s in sorted(set(os_) - set(ns))])
    block("İçeriği değişen şemalar", [f"- `{s}`" for s in sorted(set(os_) & set(ns)) if os_[s] != ns[s]])
    return parts


def claude_version() -> str | None:
    binary = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not binary:
        return None
    try:
        out = subprocess.run(
            [binary, "--version"], capture_output=True, text=True, timeout=30
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def run_claude(prompt: str) -> bool:
    binary = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not binary:
        log("UYARI: claude CLI bulunamadı; güncelleme atlandı.")
        return False
    cmd = [
        binary,
        "-p",
        prompt,
        "--add-dir",
        str(SKILL_DIR),
        "--permission-mode",
        "acceptEdits",
        "--allowedTools",
        "Read,Edit,Write,Bash(curl:*),Bash(python3:*),Bash(python:*)",
    ]
    try:
        with LOG.open("a", encoding="utf-8") as fh:
            proc = subprocess.run(cmd, stdout=fh, stderr=fh, timeout=1800)
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        log(f"UYARI: claude çalıştırılamadı: {exc}")
        return False


def main() -> int:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    log("OpenAPI şeması indiriliyor...")
    try:
        fetch(SCHEMA_URL, LATEST)
    except Exception as exc:  # ağ/JSON hatası
        log(f"HATA: şema indirilemedi: {exc}")
        return 1

    new_spec = json.loads(LATEST.read_text(encoding="utf-8"))

    old_version = VERSION_FILE.read_text(encoding="utf-8").strip() if VERSION_FILE.exists() else None
    current_version = claude_version()
    version_changed = bool(current_version and old_version and current_version != old_version)

    changed = False
    report = DOCS_DIR / f"changelog-{date.today().isoformat()}.md"

    if not SNAPSHOT.exists():
        shutil.copyfile(LATEST, SNAPSHOT)
        log(f"İlk snapshot kaydedildi: {SNAPSHOT}")
    else:
        old_spec = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        parts = diff_specs(old_spec, new_spec)
        if parts:
            changed = True
            head = (
                "# EVREN OpenAPI değişiklik raporu\n\n"
                f"- Tarih: {date.today().isoformat()}\n"
                f"- Önceki: {old_spec.get('openapi')} / {old_spec.get('info', {}).get('title')}\n"
                f"- Yeni: {new_spec.get('openapi')} / {new_spec.get('info', {}).get('title')}\n\n"
            )
            report.write_text(head + "\n\n".join(parts) + "\n", encoding="utf-8")
            shutil.copyfile(LATEST, SNAPSHOT)
            log(f"Değişiklik tespit edildi: {report}")
        else:
            shutil.copyfile(LATEST, SNAPSHOT)
            log("OpenAPI değişikliği yok.")

    if not changed and not version_changed:
        if current_version and current_version != old_version:
            VERSION_FILE.write_text(current_version + "\n", encoding="utf-8")
        return 0

    prompt_parts = [
        "EVREN LLM API skill'ini kendi kendine kontrol et ve gerekirse onar.",
        f"Skill dizini: {SKILL_DIR}",
        "Yalnızca bu dizindeki dosyaları düzenle.",
    ]
    if changed:
        prompt_parts += [
            f"OpenAPI şeması değişti. Değişiklik raporu: {report}",
            f"Yeni tam şema: {LATEST}",
            "SKILL.md ve scripts/evren_api.py dosyalarını yeni şemaya göre güncelle;",
            "yeni uç/alan varsa script'e komut ekle, kalkan varsa temizle.",
        ]
    if version_changed:
        prompt_parts += [
            f"Claude Code sürümü değişti: {old_version} -> {current_version}.",
            "scripts/evren_api.py ve scripts/refresh_docs.py içindeki CLI çağrılarını",
            "(claude -p, --add-dir, --permission-mode, --allowedTools) ve dosya yollarını",
            "bu sürümle uyumlu mu diye doğrula; bozulan bir şey varsa düzelt.",
        ]
    prompt_parts += [
        "Geçici kota/fiyat değerlerini SKILL.md'ye yazma.",
        "Gerçek API davranışı şemayla çelişirse gerçek davranışı not düş.",
        "Bitince kısa bir özet yaz.",
    ]

    ok = run_claude("\n".join(prompt_parts))
    if ok:
        log("Skill kontrolü/güncellemesi tamamlandı.")
        if current_version:
            VERSION_FILE.write_text(current_version + "\n", encoding="utf-8")
    else:
        log("UYARI: skill güncellemesi tamamlanamadı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
