from __future__ import annotations

import os
from pathlib import Path
from unittest import mock

from core import ai_ecosystem, bootstrap
from core import platform_info as pi


def _fake_info(tmp_path: Path, key: str = "linux") -> pi.PlatformInfo:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return pi.PlatformInfo(
        key=key,
        label="Windows 11" if key == "windows" else "Linux",
        arch="AMD64",
        native_arch="x64",
        is_64bit_os=True,
        home=home,
        config_dir=home / ".config" / "evren-code",
        cache_dir=home / ".cache" / "evren-code",
        install_dir=home / ".local" / "share" / "evren-code",
        claude_dirs=(home / ".local" / "bin",),
        powershell_exe=Path("powershell.exe") if key == "windows" else None,
    )


def test_sync_skills_safely_replaces_existing_symlink_and_imports_sibling_skills(tmp_path: Path):
    info = _fake_info(tmp_path)

    # Pre-existing symlink target that MUST NOT have its contents deleted by rmtree!
    external_evren = tmp_path / "external_evren_skill"
    external_evren.mkdir()
    precious_file = external_evren / "DO_NOT_DELETE.txt"
    precious_file.write_text("precious", encoding="utf-8")

    claude_skills = info.home / ".claude" / "skills"
    claude_skills.mkdir(parents=True)
    os.symlink(external_evren, claude_skills / "evren-llm-api", target_is_directory=True)

    # Existing user skills in ~/.codex/skills and ~/.gemini/config/skills
    codex_skill = info.home / ".codex" / "skills" / "biletinial-api"
    codex_skill.mkdir(parents=True)
    (codex_skill / "SKILL.md").write_text("---\nname: biletinial-api\n---\n", encoding="utf-8")

    gemini_dup = info.home / ".gemini" / "config" / "skills" / "biletinial_api"
    gemini_dup.mkdir(parents=True)
    (gemini_dup / "SKILL.md").write_text("---\nname: biletinial-api\n---\n", encoding="utf-8")

    gemini_unique = info.home / ".gemini" / "config" / "skills" / "tcmb-fx"
    gemini_unique.mkdir(parents=True)
    (gemini_unique / "SKILL.md").write_text("---\nname: tcmb-fx\n---\n", encoding="utf-8")

    report = ai_ecosystem.sync_skills(info)

    # 1. Precious external file was NOT deleted when replacing symlink!
    assert precious_file.is_file()
    # 2. Primary shared hub ~/.agents/skills/evren-llm-api created
    assert (info.home / ".agents" / "skills" / "evren-llm-api" / "SKILL.md").is_file()
    # 3. Claude skills has evren-llm-api, biletinial-api, and tcmb-fx (without duplicate biletinial_api!)
    assert (claude_skills / "evren-llm-api" / "SKILL.md").is_file()
    assert (claude_skills / "biletinial-api" / "SKILL.md").is_file()
    assert (claude_skills / "tcmb-fx" / "SKILL.md").is_file()
    assert not (claude_skills / "biletinial_api").exists()
    # 4. Existing sibling root ~/.codex/skills also received evren-llm-api
    assert (info.home / ".codex" / "skills" / "evren-llm-api" / "SKILL.md").is_file()
    assert "biletinial-api" in report.imported_skills
    assert "tcmb-fx" in report.imported_skills


def test_sync_follows_configured_skill_dirs_and_keeps_existing_content(tmp_path, monkeypatch):
    info = _fake_info(tmp_path)
    claude = info.home / "Claude Profile" / "skills"
    codex = tmp_path / "Codex Profile" / "skills"
    gemini = tmp_path / "Gemini Profile" / ".gemini" / "skills"
    opencode = tmp_path / "XDG Profile" / "opencode" / "skills"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", "~/Claude Profile")
    monkeypatch.setenv("CODEX_HOME", str(codex.parent))
    monkeypatch.setenv("GEMINI_CLI_HOME", str(gemini.parent.parent))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(opencode.parent.parent))
    monkeypatch.delenv("OPENCODE_CONFIG_DIR", raising=False)

    for directory, name in [(codex, "sample"), (gemini, "gemini-sample"), (opencode, "opencode-sample")]:
        skill = directory / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(name, encoding="utf-8")
    existing = claude / "sample"
    existing.mkdir(parents=True)
    (existing / "SKILL.md").write_text("preserve", encoding="utf-8")
    alias = info.home / ".codex" / "skills"
    alias.parent.mkdir()
    alias.symlink_to(codex, target_is_directory=True)

    report = ai_ecosystem.sync_skills(info)

    assert report.claude_skill_dir == claude
    assert report.discovered_roots == [codex, gemini, opencode]
    assert report.imported_skills == ["gemini-sample", "opencode-sample"]
    assert (existing / "SKILL.md").read_text(encoding="utf-8") == "preserve"
    imported = claude / "gemini-sample"
    assert imported.resolve() == gemini / "gemini-sample"
    inode = imported.lstat().st_ino
    sentinel = report.shared_hub / "evren-llm-api" / "local-note.md"
    sentinel.write_text("keep", encoding="utf-8")

    assert ai_ecosystem.sync_skills(info).imported_skills == []
    assert imported.lstat().st_ino == inode
    assert sentinel.read_text(encoding="utf-8") == "keep"
    assert not (info.home / ".claude").exists()


def test_copy_fallback_installs_a_skill_without_overwriting_it(tmp_path):
    info = _fake_info(tmp_path)
    source = tmp_path / "source"
    destination = tmp_path / "target"
    source.mkdir()
    (source / "SKILL.md").write_text("payload", encoding="utf-8")
    with mock.patch("core.ai_ecosystem.os.symlink", side_effect=PermissionError):
        assert ai_ecosystem.link_or_copy_dir(source, destination, info) == "copied"
    (destination / "SKILL.md").write_text("custom", encoding="utf-8")
    assert ai_ecosystem.link_or_copy_dir(source, destination, info) == "existing"
    assert (destination / "SKILL.md").read_text(encoding="utf-8") == "custom"


def test_skill_catalog_reads_frontmatter_and_deduplicates_display_names(tmp_path):
    hub = tmp_path / "hub"
    report = ai_ecosystem.SkillSyncReport(hub, tmp_path / "claude")
    for slug, yaml_header in [
        ("zor", "name: Zor\ncategory: Özel\ndescription: >-\n  İlk satır\n  ikinci satır"),
        ("gmail", "name: Alfa\ndescription: Kısa açıklama"),
        ("z-legacy", "name: Alfa\ndescription: Eski kopya"),
    ]:
        folder = hub / slug
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(f"---\n{yaml_header}\n---\n", encoding="utf-8")
    entries = ai_ecosystem.skill_catalog(report)
    assert entries == [
        {"name": "Alfa", "description": "Kısa açıklama", "category": "İletişim ve çeviri", "inferred_category": True},
        {"name": "Zor", "description": "İlk satır ikinci satır", "category": "Özel", "inferred_category": False},
    ]


def test_detect_dev_tools_rejects_windows_store_python_stub(tmp_path: Path):
    info = _fake_info(tmp_path, key="windows")
    store_stub = info.home / "AppData" / "Local" / "Microsoft" / "WindowsApps" / "python.exe"
    store_stub.parent.mkdir(parents=True)
    store_stub.write_text("", encoding="utf-8")

    assert pi.is_windows_store_stub(store_stub) is True

    with mock.patch("core.platform_info.find_working_python", return_value=(None, None)), \
         mock.patch("core.bootstrap._probe_binary_version", return_value=(None, None)), \
         mock.patch("shutil.which", return_value=None):
        tools = bootstrap.detect_dev_tools(info)

    by_id = {t.id: t for t in tools}
    assert by_id["python"].installed is False
    assert by_id["git"].installed is False
    assert by_id["node"].installed is False


def test_write_bootstrap_md_contains_actionable_user_scope_commands_and_no_secrets(tmp_path: Path):
    info = _fake_info(tmp_path, key="windows")
    workdir = tmp_path / "work"
    report = ai_ecosystem.SkillSyncReport(
        shared_hub=info.home / ".agents" / "skills",
        claude_skill_dir=info.home / ".claude" / "skills",
        discovered_roots=[info.home / ".codex" / "skills"],
        imported_skills=["tcmb-fx", "biletinial-api"],
        all_claude_skills=["evren-llm-api", "tcmb-fx", "biletinial-api"],
        distributed_to=[str(info.home / ".codex" / "skills")],
    )
    tools = [
        bootstrap.DevToolStatus("git", "Git (Sürüm Kontrolü & Bash)", False, None, None, "Git.Git"),
        bootstrap.DevToolStatus("python", "Python 3.12", False, None, None, "Python.Python.3.12"),
        bootstrap.DevToolStatus("node", "Node.js LTS", True, "v22.11.0", "C:/node.exe", "OpenJS.NodeJS.LTS"),
    ]
    clis = [
        ai_ecosystem.AiCliInfo("codex", "OpenAI Codex CLI", Path("C:/codex.cmd"), info.home / ".codex" / "skills", True),
    ]

    md_path = bootstrap.write_bootstrap_md(info, workdir, report, tools, clis)
    text = md_path.read_text(encoding="utf-8")
    assert "Git.Git" in text
    assert "Python.Python.3.12" in text
    assert "--scope user" in text
    assert "tcmb-fx" in text
    assert "evren_llm_" not in text


def test_automatic_winget_installer_invokes_user_scope_for_missing_tools(tmp_path: Path):
    info = _fake_info(tmp_path, key="windows")
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        return mock.Mock(returncode=0, stdout="Successfully installed", stderr="")

    logs: list[str] = []
    with mock.patch("core.bootstrap._find_winget", return_value=Path("C:/WindowsApps/winget.exe")), \
         mock.patch("subprocess.run", side_effect=fake_run):
        results = bootstrap.install_missing_tools(info, ["git", "python"], log=logs.append)

    assert results == {"git": True, "python": True}
    assert len(calls) == 2
    assert any("Git.Git" in arg for arg in calls[0])
    assert "--scope" in calls[0] and "user" in calls[0]
    assert any("Python.Python.3.12" in arg for arg in calls[1])
