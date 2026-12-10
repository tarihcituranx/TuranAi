"""Bilgisayardaki mevcut AI CLI araçlarını ve ortak beceri (skill) dizinlerini keşfetme & eşitleme."""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import platform_info as pi
from .platform_info import PlatformInfo, no_window_flags, resource_path

_SYNC_LOCK = threading.Lock()


@dataclass(frozen=True)
class AiCliInfo:
    id: str
    name: str
    path: Path | None
    skill_dir: Path
    installed: bool


@dataclass
class SkillSyncReport:
    shared_hub: Path
    claude_skill_dir: Path
    discovered_roots: list[Path] = field(default_factory=list)
    imported_skills: list[str] = field(default_factory=list)
    all_claude_skills: list[str] = field(default_factory=list)
    distributed_to: list[str] = field(default_factory=list)


def _is_link_or_junction(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        mount_point = getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)
        return getattr(path.lstat(), "st_reparse_tag", None) == mount_point
    except OSError:
        return False


def _unlink_directory_link(path: Path) -> None:
    if path.is_symlink():
        path.unlink(missing_ok=True)
    else:
        path.rmdir()


def _copy_new_skill(src: Path, dst: Path) -> bool:
    try:
        dst.mkdir()
    except FileExistsError:
        return False
    try:
        shutil.copytree(src, dst, dirs_exist_ok=True, symlinks=True)
    except OSError:
        shutil.rmtree(dst, ignore_errors=True)
        raise
    return True


def link_or_copy_dir(src: Path, dst: Path, info: PlatformInfo) -> str:
    """Boş hedefe platforma uygun bağlantıyı, gerekirse bir kopyayı yerleştirir."""
    if _is_link_or_junction(dst) and not (dst / "SKILL.md").is_file():
        _unlink_directory_link(dst)
    if dst.exists():
        return "existing"
    dst.parent.mkdir(parents=True, exist_ok=True)
    source = src.resolve(strict=True)

    if info.key == "windows":
        try:
            proc = subprocess.run(
                [
                    str(info.powershell_exe or "powershell.exe"), "-NoProfile", "-NonInteractive",
                    "-Command", "$ErrorActionPreference = 'Stop'; New-Item -ItemType Junction "
                    "-Path $env:EVREN_SKILL_LINK -Target $env:EVREN_SKILL_SOURCE | Out-Null",
                ],
                env={**os.environ, "EVREN_SKILL_LINK": str(dst), "EVREN_SKILL_SOURCE": str(source)},
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=no_window_flags(),
            )
            if proc.returncode == 0 and _is_link_or_junction(dst):
                return "linked"
        except (OSError, subprocess.SubprocessError):
            pass

    link_target = source if info.key == "windows" else os.path.relpath(source, dst.parent.resolve())
    try:
        os.symlink(link_target, dst, target_is_directory=True)
        return "linked"
    except FileExistsError:
        return "existing"
    except OSError:
        pass

    return "copied" if _copy_new_skill(source, dst) else "existing"


def _canonical_slug(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def _configured_dir(variable: str, default: Path, home: Path) -> Path:
    value = os.environ.get(variable)
    if not value:
        return default
    path = Path(value)
    if path.parts and path.parts[0] == "~":
        return home.joinpath(*path.parts[1:])
    return path if path.is_absolute() else default


def shared_skill_dir(info: PlatformInfo) -> Path:
    return info.home / ".agents" / "skills"


def claude_config_dir(info: PlatformInfo) -> Path:
    return _configured_dir("CLAUDE_CONFIG_DIR", info.home / ".claude", info.home)


def claude_skill_dir(info: PlatformInfo) -> Path:
    return claude_config_dir(info) / "skills"


def _cli_skill_dirs(info: PlatformInfo) -> dict[str, Path]:
    h = info.home
    gemini_home = _configured_dir("GEMINI_CLI_HOME", h, h)
    xdg_config = _configured_dir("XDG_CONFIG_HOME", h / ".config", h)
    return {
        "claude": claude_skill_dir(info),
        "codex": _configured_dir("CODEX_HOME", h / ".codex", h) / "skills",
        "gemini": gemini_home / ".gemini" / "skills",
        "agy": h / ".gemini" / "config" / "skills",
        "opencode": _configured_dir("OPENCODE_CONFIG_DIR", xdg_config / "opencode", h) / "skills",
        "aider": shared_skill_dir(info),
    }


def _find_cli_binary(info: PlatformInfo, names: tuple[str, ...]) -> Path | None:
    extra_dirs: list[Path] = [info.home / ".local" / "bin"]
    if info.key == "windows":
        appdata = Path(os.environ.get("APPDATA") or (info.home / "AppData" / "Roaming"))
        local = Path(os.environ.get("LOCALAPPDATA") or (info.home / "AppData" / "Local"))
        extra_dirs += [appdata / "npm", local / "Programs" / "claude"]
    else:
        extra_dirs += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]

    for name in names:
        for d in extra_dirs:
            cand = d / name
            if cand.is_file():
                return cand
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def detect_ai_clis(info: PlatformInfo) -> list[AiCliInfo]:
    """Bilgisayarda kurulu AI CLI araçlarını ve beceri dizinlerini tespit eder."""
    win = info.key == "windows"
    directories = _cli_skill_dirs(info)
    specs = [
        ("claude", "Claude Code", ("claude.exe", "claude.cmd") if win else ("claude",)),
        ("codex", "OpenAI Codex CLI", ("codex.cmd", "codex.exe") if win else ("codex",)),
        ("gemini", "Google Gemini CLI", ("gemini.cmd", "gemini.exe") if win else ("gemini",)),
        ("agy", "Antigravity CLI", ("agy.cmd", "agy.exe") if win else ("agy",)),
        ("opencode", "OpenCode CLI", ("opencode.exe", "opencode.cmd") if win else ("opencode",)),
        ("aider", "Aider CLI", ("aider.exe", "aider.cmd") if win else ("aider",)),
    ]
    out: list[AiCliInfo] = []
    for cid, label, bins in specs:
        found = pi.find_claude(info) if cid == "claude" else _find_cli_binary(info, bins)
        out.append(AiCliInfo(cid, label, found, directories[cid], found is not None))
    return out


def candidate_skill_roots(info: PlatformInfo) -> list[Path]:
    """Öncelik sırasıyla bilinen tüm AI beceri (skill) kök klasörleri."""
    h = info.home
    directories = _cli_skill_dirs(info)
    return list(dict.fromkeys([
        shared_skill_dir(info),
        directories["codex"],
        h / ".codex" / "skills",
        directories["agy"],
        h / ".gemini" / "antigravity-cli" / "skills",
        h / ".gemini" / "antigravity" / "skills",
        directories["gemini"],
        h / ".gemini" / "skills",
        h / ".cursor" / "skills",
        directories["opencode"],
        _configured_dir("XDG_CONFIG_HOME", h / ".config", h) / "opencode" / "skills",
        h / ".opencode" / "skills",
    ]))


def _iter_valid_skills(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    skills: list[Path] = []
    try:
        entries = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return []
    for entry in entries:
        if entry.name.startswith("."):
            continue
        try:
            if entry.is_dir() and (entry / "SKILL.md").is_file():
                skills.append(entry)
        except OSError:
            continue
    return skills


def _skill_metadata(path: Path) -> dict:
    try:
        with (path / "SKILL.md").open(encoding="utf-8-sig") as stream:
            lines = stream.read(32768).splitlines()
        if not lines or lines[0].strip() != "---":
            return {}
        end = next((index for index, line in enumerate(lines[1:], 1) if line.strip() == "---"), None)
        if end is None:
            return {}
        data = yaml.safe_load("\n".join(lines[1:end]))
        return data if isinstance(data, dict) else {}
    except (OSError, UnicodeError, yaml.YAMLError, RecursionError):
        return {}


_SKILL_CATEGORIES = (
    ("Seyahat ve ulaşım", ("seyahat", "booking", "flixbus", "interrail", "obilet", "skyscanner", "flights",
                           "tcdd", "kentkart", "gtfs", "qrdurak", "routes", "biletim", "samkart")),
    ("Etkinlik", ("biletinial", "iticket")),
    ("Kamu ve başvurular", ("cimer", "basvuru", "atakum", "alo153", "trabis", "yedas", "eczane", "yks")),
    ("Hava ve iklim", ("weather", "mgm", "tuya")),
    ("Finans", ("finans", "tcmb", "currency")),
    ("İletişim ve çeviri", ("gmail", "deepl", "translate")),
    ("Ağ ve sistem", ("speedtest", "modem", "dns", "server", "sunucu", "ssh", "pipewire", "easyeffects",
                      "uptimerobot", "proxy", "tunneling", "web-check", "whois", "xui")),
    ("Geliştirme", ("frontend", "android", "cicd", "github", "docs", "skill", "evren", "proje", "visualize")),
    ("Alışveriş ve kargo", ("cargo", "kargo", "scraper", "turkcell")),
    ("Medya ve oyun", ("samsung", "mpv", "modding")),
)


def skill_catalog(report: SkillSyncReport) -> list[dict[str, str | bool]]:
    """Kullanıcının becerilerini yerel ön bilgilerinden okur."""
    entries: dict[str, dict[str, str | bool]] = {}
    for root in dict.fromkeys([report.claude_skill_dir, report.shared_hub, *report.discovered_roots]):
        for path in _iter_valid_skills(root):
            slug = _canonical_slug(path.name)
            if slug in entries:
                continue
            data = _skill_metadata(path)
            metadata = data.get("metadata")
            category = data.get("category") or (metadata.get("category") if isinstance(metadata, dict) else None)
            declared_category = category.strip()[:100] if isinstance(category, str) else ""
            inferred_category = next((label for label, terms in _SKILL_CATEGORIES if any(term in slug for term in terms)), "")
            name = data.get("name")
            description = data.get("description")
            name = name.strip()[:120] if isinstance(name, str) and name.strip() else path.name
            entries.setdefault(_canonical_slug(name), {
                "name": name,
                "description": " ".join(description.split())[:600] if isinstance(description, str) else "",
                "category": declared_category or inferred_category,
                "inferred_category": bool(inferred_category and not declared_category),
            })
    return sorted(entries.values(), key=lambda skill: str(skill["name"]).casefold())


def sync_skills(info: PlatformInfo) -> SkillSyncReport:
    """Gömülü beceriyi dağıtır ve bulunan kullanıcı becerilerini Claude'a bağlar."""
    with _SYNC_LOCK:
        return _sync_skills(info)


def _sync_skills(info: PlatformInfo) -> SkillSyncReport:
    shared_hub = shared_skill_dir(info)
    claude_dir = claude_skill_dir(info)
    shared_hub.mkdir(parents=True, exist_ok=True)
    claude_dir.mkdir(parents=True, exist_ok=True)

    # 1. evren-llm-api becerisini birincil ortak merkeze yerleştir
    payload_src = resource_path("payload/evren-llm-api")
    hub_evren = shared_hub / "evren-llm-api"
    if _is_link_or_junction(hub_evren) and not (hub_evren / "SKILL.md").is_file():
        _unlink_directory_link(hub_evren)
    _copy_new_skill(payload_src, hub_evren)
    if not (hub_evren / "SKILL.md").is_file():
        raise FileExistsError(f"Ortak beceri yolunda SKILL.md bulunamadı: {hub_evren}")

    # 2. Claude Code ve mevcut kardeş AI skill köklerine bağla
    link_or_copy_dir(hub_evren, claude_dir / "evren-llm-api", info)
    distributed: list[str] = []
    discovered_roots: list[Path] = []
    seen_roots = {shared_hub.resolve(), claude_dir.resolve()}

    for root in candidate_skill_roots(info):
        if not root.is_dir():
            continue
        real_root = root.resolve()
        if real_root in seen_roots:
            continue
        seen_roots.add(real_root)
        discovered_roots.append(root)
        target = root / "evren-llm-api"
        try:
            link_or_copy_dir(hub_evren, target, info)
            if (target / "SKILL.md").is_file():
                distributed.append(str(root))
        except OSError:
            pass

    known_claude = {_canonical_slug(p.name) for p in _iter_valid_skills(claude_dir)}
    known_hub = {_canonical_slug(p.name) for p in _iter_valid_skills(shared_hub)}
    imported: list[str] = []
    for root in [shared_hub] + discovered_roots:
        for skill_path in _iter_valid_skills(root):
            slug = _canonical_slug(skill_path.name)
            dst_claude = claude_dir / skill_path.name
            hub_slot = shared_hub / skill_path.name
            try:
                if slug not in known_hub:
                    link_or_copy_dir(skill_path, hub_slot, info)
                    if (hub_slot / "SKILL.md").is_file():
                        known_hub.add(slug)
                if slug not in known_claude:
                    link_or_copy_dir(skill_path, dst_claude, info)
                    if (dst_claude / "SKILL.md").is_file():
                        known_claude.add(slug)
                        imported.append(skill_path.name)
            except OSError:
                continue

    all_claude = sorted(p.name for p in _iter_valid_skills(claude_dir))
    return SkillSyncReport(
        shared_hub=shared_hub,
        claude_skill_dir=claude_dir,
        discovered_roots=discovered_roots,
        imported_skills=sorted(imported),
        all_claude_skills=all_claude,
        distributed_to=distributed,
    )
