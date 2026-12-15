"""Geliştirici araçları (Git, Python, Node.js) tespiti, `.md` ajan görevi üretimi ve otomatik kurucu."""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import ai_ecosystem, claude_setup, keystore, terminal
from . import platform_info as pi
from .platform_info import PlatformInfo, no_window_flags

PYTHON_FALLBACK_URLS = {
    "x64": "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe",
    "arm64": "https://www.python.org/ftp/python/3.12.8/python-3.12.8-arm64.exe",
}
GIT_RELEASES_API = "https://api.github.com/repos/git-for-windows/git/releases/latest"


@dataclass(frozen=True)
class DevToolStatus:
    id: str
    label: str
    installed: bool
    version: str | None
    path: str | None
    winget_id: str


def _probe_binary_version(info: PlatformInfo, names: tuple[str, ...], extra_dirs: list[Path] | None = None) -> tuple[Path | None, str | None]:
    candidates: list[Path] = []
    for d in (extra_dirs or []):
        for n in names:
            p = d / n
            if p.is_file():
                candidates.append(p)
    for n in names:
        w = shutil.which(n)
        if w:
            candidates.append(Path(w))

    seen: set[str] = set()
    for cand in candidates:
        k = str(cand).lower()
        if k in seen or not cand.is_file():
            continue
        seen.add(k)
        try:
            proc = subprocess.run(
                [str(cand), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
                creationflags=no_window_flags() if info.key == "windows" else 0,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return cand, proc.stdout.strip().splitlines()[0]
        except Exception:
            continue
    return None, None


def _find_winget(info: PlatformInfo) -> Path | None:
    if info.key != "windows":
        return None
    local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
    cand = local / "Microsoft" / "WindowsApps" / "winget.exe"
    if cand.is_file():
        return cand
    w = shutil.which("winget.exe") or shutil.which("winget")
    return Path(w) if w else None


def detect_dev_tools(info: PlatformInfo) -> list[DevToolStatus]:
    """Git, Python 3 (Microsoft Store sahte kısayolunu eleyerek) ve Node.js durumunu döndürür."""
    win = info.key == "windows"
    local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
    pf = Path(os.environ.get("ProgramFiles") or "C:/Program Files")

    git_dirs = [pf / "Git" / "cmd", local / "Programs" / "Git" / "cmd"] if win else []
    git_path, git_ver = _probe_binary_version(info, ("git.exe",) if win else ("git",), git_dirs)

    py_path, py_ver = pi.find_working_python(info)

    node_dirs = [pf / "nodejs", local / "Programs" / "nodejs"] if win else []
    node_path, node_ver = _probe_binary_version(info, ("node.exe",) if win else ("node",), node_dirs)

    return [
        DevToolStatus("git", "Git (Sürüm Kontrolü & Git Bash)", git_path is not None, git_ver, str(git_path) if git_path else None, "Git.Git"),
        DevToolStatus("python", "Python 3.12 (Kod & Betik Motoru)", py_path is not None, f"Python {py_ver}" if py_ver else None, str(py_path) if py_path else None, "Python.Python.3.12"),
        DevToolStatus("node", "Node.js LTS (Web & JavaScript)", node_path is not None, node_ver, str(node_path) if node_path else None, "OpenJS.NodeJS.LTS"),
    ]


# Linux dağıtımlarının paket yöneticileri ve araç başına paket adları.
LINUX_MANAGERS = {
    "apt-get": (["apt-get", "install", "-y"], {"git": ["git"], "python": ["python3", "python3-venv", "python3-pip"], "node": ["nodejs", "npm"]}),
    # Fedora: npm, nodejs paketiyle birlikte gelir (developer.fedoraproject.org).
    "dnf": (["dnf", "install", "-y"], {"git": ["git"], "python": ["python3", "python3-pip"], "node": ["nodejs"]}),
    "pacman": (["pacman", "-S", "--needed", "--noconfirm"], {"git": ["git"], "python": ["python", "python-pip"], "node": ["nodejs", "npm"]}),
}


def linux_install_command(tool_ids: list[str], which: Callable[[str], str | None] = shutil.which) -> list[str] | None:
    """Eksik araçlar için dağıtımın paket yöneticisi komutu (yönetici yetkisi önek olmadan)."""
    for manager, (base, packages) in LINUX_MANAGERS.items():
        if which(manager):
            names = [name for tid in tool_ids for name in packages.get(tid, [])]
            return base + names if names else None
    return None


def write_bootstrap_md(
    info: PlatformInfo,
    workdir: Path,
    ecosystem: ai_ecosystem.SkillSyncReport,
    tools: list[DevToolStatus],
    clis: list[ai_ecosystem.AiCliInfo],
) -> Path:
    """Mevcut AI CLI veya TuranX Code'un adım adım uygulayacağı dinamik ortam kurulum belgesi (gizli veri içermez)."""
    workdir.mkdir(parents=True, exist_ok=True)
    md_path = workdir / "ORTAM_KURULUMU.md"

    missing = [t for t in tools if not t.installed]
    installed_clis = [c for c in clis if c.installed]

    tool_lines = [
        f"- **{'[KURULU]' if t.installed else '[EKSİK]'}** {t.label}"
        + (f" — `{t.version}` (`{t.path}`)" if t.installed else (f" — winget kimliği: `{t.winget_id}`" if info.key == "windows" else ""))
        for t in tools
    ]

    cli_lines = (
        [f"- **{c.name}**: `{c.path}` (Beceri dizini: `{c.skill_dir}`)" for c in installed_clis]
        if installed_clis
        else ["- Ek AI CLI bulunamadı (TuranX Code / Claude Code birincil asistan)."]
    )

    if info.key == "windows":
        cmd_lines = [
            f"winget install --exact --id {t.winget_id} --scope user --accept-source-agreements --accept-package-agreements"
            for t in missing
        ] or ["# Tüm temel kodlama araçları zaten kurulu!"]
    elif info.key == "macos":
        brew_map = {"git": "git", "python": "python", "node": "node"}
        cmd_lines = [f"brew install {brew_map.get(t.id, t.id)}" for t in missing] or ["# Tüm temel araçlar kurulu!"]
    else:
        command = linux_install_command([t.id for t in missing]) if missing else None
        cmd_lines = ([f"sudo {shlex.join(command)}"] if command
                     else ["# Dağıtımın paket yöneticisiyle git, python3 ve nodejs paketlerini kurun"] if missing
                     else ["# Tüm temel araçlar kurulu!"])
    shell = {"windows": "powershell", "macos": "bash"}.get(info.key, "bash")
    if info.key == "windows":
        install_note = "kullanıcı düzeyinde (`--scope user`, yönetici izni gerekmez) kur"
    elif info.key == "macos":
        install_note = "Homebrew ile kur (Homebrew yoksa önce kullanıcıya https://brew.sh adresini göster)"
    else:
        install_note = ("dağıtımın paket yöneticisiyle kur. `sudo` parola ister: komutu kendin çalıştırmaya çalışma, "
                        "kullanıcıya kopyalayıp kendi terminalinde çalıştırmasını söyle ve bitince haber vermesini iste")
    verify = ("`git --version`, `python --version` ve `node --version`" if info.key == "windows"
              else "`git --version`, `python3 --version` ve `node --version`")

    skills_preview = ", ".join(ecosystem.all_claude_skills[:25]) or "evren-llm-api"
    if len(ecosystem.all_claude_skills) > 25:
        skills_preview += f" (+{len(ecosystem.all_claude_skills) - 25} diğer)"

    content = (
        "# TuranX Code — Otomatik Geliştirici Ortamı Kurulum Görevi\n\n"
        "Bu belge TuranX Code tarafından bilgisayardaki eksik kodlama araçlarını adım adım kurmak ve "
        "doğrulamak için üretilmiştir. Gizli bilgi (anahtar, parola) içermez.\n\n"
        "## 1. Sistem Özeti\n"
        f"- **İşletim Sistemi:** {info.label} ({info.native_arch})\n"
        f"- **Ortak Beceri Merkezi:** `{ecosystem.shared_hub}`\n"
        f"- **TuranX Code Aktif Beceri Sayısı:** {len(ecosystem.all_claude_skills)} (`{skills_preview}`)\n\n"
        "## 2. Tespit Edilen AI Araçları\n"
        + "\n".join(cli_lines)
        + "\n\n## 3. Kodlama Araçları Durumu\n"
        + "\n".join(tool_lines)
        + "\n\n## 4. Ajan İçin Adım Adım Uygulama Talimatı\n"
        "1. Kullanıcıya sade Türkçeyle hangi araçların kurulu, hangilerinin eksik olduğunu tek paragrafta özetle.\n"
        f"2. Eksik olan araçları {install_note}:\n\n"
        f"```{shell}\n"
        + "\n".join(cmd_lines)
        + "\n```\n\n"
        f"3. Kurulum bittikten sonra {verify} çıktılarını kontrol et"
        + (" (PATH'i yenilemek için `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + "
           "[Environment]::GetEnvironmentVariable('Path','User')` çalıştır).\n" if info.key == "windows" else ".\n")
        + "4. Son olarak kullanıcıya her şeyin hazır olduğunu söyle ve ilk projesini başlatmak için ne yapmak istediğini sor.\n"
    )
    md_path.write_text(content, encoding="utf-8")
    return md_path


def build_evren_bootstrap_prompt(md_path: Path) -> str:
    return (
        f"'{md_path.name}' dosyasını oku. Kullanıcıyla sade Türkçeyle konuşarak eksik geliştirici araçlarını "
        "belgedeki talimatlara göre adım adım kur, sürümlerini doğrula ve sonucu özetle."
    )


def launch_external_ai_bootstrap(
    info: PlatformInfo,
    cli: ai_ecosystem.AiCliInfo,
    workdir: Path,
    md_path: Path,
) -> None:
    """Bilgisayarda tespit edilen mevcut bir AI CLI'ı `ORTAM_KURULUMU.md` göreviyle yeni terminalde başlatır."""
    if not cli.installed or not cli.path:
        raise RuntimeError(f"{cli.name} çalıştırılabilir dosyası bulunamadı.")

    prompt = build_evren_bootstrap_prompt(md_path)
    if cli.id == "claude" and (info.config_dir / "settings.json").is_file():
        claude_setup.launch(
            info,
            cli.path,
            info.config_dir / "settings.json",
            workdir,
            f"TuranX Code Ortam Kurucu — {cli.name}",
            initial_prompt=prompt,
        )
        return

    cmd_map = {
        "codex": [str(cli.path), prompt],
        "gemini": [str(cli.path), "-i", prompt],
        "agy": [str(cli.path), "-i", prompt],
        # OpenCode ve Aider'da istemle etkileşimli başlatmanın belgelenmiş bir yolu yok
        # (aider --message tek yanıt verip çıkar); araç düz açılır, kullanıcıya ne yazacağı gösterilir.
        "opencode": [str(cli.path)],
        "aider": [str(cli.path), "--read", str(md_path)],
    }
    argv = cmd_map.get(cli.id, [str(cli.path), prompt])
    hint = f"Açılan araca şunu yazın: {prompt}" if prompt not in argv else ""

    if info.key == "windows":
        q = keystore.ps_single_quote
        ps_file = info.config_dir / f"bootstrap_{cli.id}.ps1"
        info.config_dir.mkdir(parents=True, exist_ok=True)
        args_lit = ", ".join(q(a) for a in argv[1:])
        ps_body = (
            "try { chcp.com 65001 > $null } catch {}\n"
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8\n"
            f"Set-Location -LiteralPath {q(str(workdir))}\n"
            f"Write-Host '=== {cli.name} ile Ortam Kurulumu ===' -ForegroundColor Cyan\n"
            + (f"Write-Host {q(hint)} -ForegroundColor Yellow\n" if hint else "")
            + 
            f"$a = @({args_lit})\n"
            f"& {q(argv[0])} @a\n"
            "[void](Read-Host 'Pencereyi kapatmak icin Enter tusuna basin')\n"
        )
        ps_file.write_text(ps_body, encoding="utf-8-sig")
        ps = str(info.powershell_exe or "powershell.exe")
        wt = shutil.which("wt.exe")
        if wt:
            subprocess.Popen([wt, "-d", str(workdir), ps, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)])
        else:
            subprocess.Popen(
                [ps, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_file)],
                cwd=str(workdir),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        return

    quoted = " ".join(shlex.quote(a) for a in argv)
    say = f"printf '%s\\n\\n' {shlex.quote(hint)} && " if hint else ""
    line = f"cd {shlex.quote(str(workdir))} && {say}{quoted}; read -r -p 'Kapatmak için Enter...'"
    terminal.open_bash_line(line, workdir)


def _direct_windows_fallback_install(info: PlatformInfo, tool_id: str, log: Callable[[str], None]) -> bool:
    """Eski Windows 10'da `winget` yoksa resmi kullanıcı kurulum paketini indirip sessiz kurar."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="turanx-code-pkg-"))
    try:
        if tool_id == "python":
            url = PYTHON_FALLBACK_URLS.get(info.native_arch, PYTHON_FALLBACK_URLS["x64"])
            installer = tmp_dir / "python-installer.exe"
            log("winget bulunamadı; resmî Python 3.12 kullanıcı paketi indiriliyor...")
            urllib.request.urlretrieve(url, installer)
            proc = subprocess.run(
                [str(installer), "/quiet", "InstallAllUsers=0", "PrependPath=1", "Include_test=0"],
                capture_output=True,
                timeout=300,
                creationflags=no_window_flags(),
            )
            return proc.returncode == 0

        if tool_id == "git":
            log("winget bulunamadı; resmî Git for Windows sürümü sorgulanıyor...")
            req = urllib.request.Request(GIT_RELEASES_API, headers={"User-Agent": "TuranXCode/2.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                rel = json.loads(r.read().decode("utf-8"))
            arch_tag = "arm64.exe" if info.native_arch == "arm64" else "64-bit.exe"
            dl_url = next(
                (
                    a["browser_download_url"]
                    for a in rel.get("assets", [])
                    if a.get("name", "").endswith(arch_tag) and "Git-" in a.get("name", "")
                ),
                None,
            )
            if not dl_url:
                return False
            installer = tmp_dir / "git-installer.exe"
            log("Git for Windows indiriliyor...")
            urllib.request.urlretrieve(dl_url, installer)
            proc = subprocess.run(
                [str(installer), "/VERYSILENT", "/NORESTART", "/NOCANCEL", "/SP-"],
                capture_output=True,
                timeout=300,
                creationflags=no_window_flags(),
            )
            return proc.returncode == 0
    except Exception as exc:
        log(f"{tool_id} doğrudan kurulum hatası: {exc}")
        return False
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return False


def _install_linux(selected: list[str], log: Callable[[str], None],
                   progress: Callable[[int, str], None] | None) -> dict[str, bool]:
    """Linux: paket yöneticisini sistemin parola penceresiyle (pkexec) tek seferde çalıştırır."""
    command = linux_install_command(selected)
    if not command:
        log("Desteklenen bir paket yöneticisi (apt, dnf, pacman) bulunamadı. Araçları dağıtımınızın paket yöneticisiyle kurun.")
        return {tid: False for tid in selected}
    printable = "sudo " + shlex.join(command)
    pkexec = shutil.which("pkexec")
    if not pkexec:
        log("Sistem parola penceresi (pkexec) yok. Şu komutu kendi terminalinizde çalıştırın:")
        log(printable)
        return {tid: False for tid in selected}
    if progress:
        progress(15, "Yönetici parolası isteniyor…")
    log("Kurulum için sistem yönetici parolanızı soracak. Komut: " + printable)
    try:
        proc = subprocess.run([pkexec, *command], capture_output=True, text=True, errors="replace", timeout=900)
    except (OSError, subprocess.SubprocessError) as exc:
        log(f"Kurulum başlatılamadı: {exc}")
        return {tid: False for tid in selected}
    if proc.returncode in (126, 127):
        log("Parola penceresi kapatıldı ya da yetki verilmedi; hiçbir şey kurulmadı.")
    elif proc.returncode != 0:
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
        log("Paket yöneticisi hata verdi: " + " / ".join(tail))
    results = {}
    names = {"git": ("git",), "python": ("python3", "python"), "node": ("node", "nodejs")}
    for tid in selected:
        ok = any(shutil.which(name) for name in names.get(tid, (tid,)))
        results[tid] = ok
        log(f"  -> {tid}: {'Kuruldu ✓' if ok else 'Kurulamadı ✗'}")
    if progress:
        progress(100, "Araç kurulum adımları tamamlandı")
    return results


def install_missing_tools(
    info: PlatformInfo,
    tool_ids: list[str],
    log: Callable[[str], None],
    progress: Callable[[int, str], None] | None = None,
) -> dict[str, bool]:
    """Hiçbir AI CLI'a ihtiyaç duymadan eksik kodlama araçlarını adım adım otomatik kurar."""
    winget_map = {
        "git": ("Git", "Git.Git"),
        "python": ("Python 3.12", "Python.Python.3.12"),
        "node": ("Node.js LTS", "OpenJS.NodeJS.LTS"),
    }
    selected = [tid for tid in tool_ids if tid in winget_map]
    results: dict[str, bool] = {}
    if not selected:
        return results

    if info.key == "linux":
        return _install_linux(selected, log, progress)

    winget = _find_winget(info)
    total = len(selected)

    for idx, tid in enumerate(selected, start=1):
        label, pkg_id = winget_map[tid]
        base_pct = int(((idx - 1) / total) * 100)
        if progress:
            progress(base_pct + 10, f"{label} kuruluyor ({idx}/{total})...")
        log(f"[{idx}/{total}] {label} kuruluyor...")

        ok = False
        if info.key == "windows":
            if winget:
                cmd = [
                    str(winget),
                    "install",
                    "--exact",
                    "--id",
                    pkg_id,
                    "--scope",
                    "user",
                    "--silent",
                    "--accept-source-agreements",
                    "--accept-package-agreements",
                    "--disable-interactivity",
                ]
                try:
                    proc = subprocess.run(
                        cmd,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=420,
                        creationflags=no_window_flags(),
                    )
                    ok = proc.returncode == 0
                    if not ok and proc.stdout:
                        log(proc.stdout.strip().splitlines()[-1])
                except Exception as exc:
                    log(f"winget hatası: {exc}")
            if not ok and tid in ("git", "python"):
                ok = _direct_windows_fallback_install(info, tid, log)
        elif info.key == "macos" and shutil.which("brew"):
            brew_pkg = {"git": "git", "python": "python", "node": "node"}[tid]
            proc = subprocess.run(["brew", "install", brew_pkg], capture_output=True, text=True, timeout=420)
            ok = proc.returncode == 0
        elif info.key == "macos":
            log(f"{label}: Homebrew bulunamadı. https://brew.sh adresinden Homebrew’u kurup yeniden deneyin.")

        results[tid] = ok
        log(f"  -> {label}: {'Kuruldu ✓' if ok else 'Kurulamadı ✗'}")

    if progress:
        progress(100, "Araç kurulum adımları tamamlandı")
    return results
