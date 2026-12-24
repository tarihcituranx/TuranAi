from __future__ import annotations

import hashlib
import io
import json
import shlex
from pathlib import Path
from unittest import mock

import pytest

from core import claude_setup
from core import platform_info as pi


def _win_info(tmp_path: Path, is_64: bool = True) -> pi.PlatformInfo:
    home = tmp_path / "Çağrı O'Neil"
    home.mkdir(exist_ok=True)
    return pi.PlatformInfo(
        key="windows",
        label="Windows 11",
        arch="AMD64" if is_64 else "x86",
        native_arch="x64" if is_64 else "x86",
        is_64bit_os=is_64,
        home=home,
        config_dir=home / "AppData" / "Roaming" / "EvrenCode",
        cache_dir=home / "AppData" / "Local" / "EvrenCode" / "cache",
        install_dir=home / "AppData" / "Local" / "Programs" / "EvrenCode",
        claude_dirs=(home / ".local" / "bin",),
        powershell_exe=Path("powershell.exe"),
    )


def test_direct_claude_download_verifies_sha256_and_reports_progress(tmp_path: Path):
    info = _win_info(tmp_path)
    fake_binary = b"MZ-FAKE-CLAUDE-BINARY-" * 1024
    digest = hashlib.sha256(fake_binary).hexdigest()
    manifest = {"platforms": {"win32-x64": {"checksum": digest, "size": len(fake_binary)}}}

    def fake_urlopen(req, timeout=30):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        if url.endswith("/latest"):
            body = b"2.1.339\n"
            headers = {"Content-Length": str(len(body))}
        elif url.endswith("/manifest.json"):
            body = json.dumps(manifest).encode("utf-8")
            headers = {"Content-Length": str(len(body))}
        else:
            body = fake_binary
            headers = {"Content-Length": str(len(body))}
        resp = io.BytesIO(body)
        resp.headers = headers  # type: ignore[attr-defined]
        resp.__enter__ = lambda s=resp: s  # type: ignore[attr-defined]
        resp.__exit__ = lambda *a: False  # type: ignore[attr-defined]
        return resp

    installed_target = info.home / ".local" / "bin" / "claude.exe"

    def fake_run(cmd, **kwargs):
        if "install" in cmd:
            installed_target.parent.mkdir(parents=True, exist_ok=True)
            installed_target.write_bytes(fake_binary)
            return mock.Mock(returncode=0, stdout="ok", stderr="")
        return mock.Mock(returncode=0, stdout="", stderr="")

    progress_events: list[tuple[int, str]] = []
    logs: list[str] = []

    with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen), \
         mock.patch("subprocess.run", side_effect=fake_run), \
         mock.patch("core.claude_setup.ensure_user_path"):
        found = claude_setup.install_claude(
            info,
            log=logs.append,
            progress=lambda pct, txt: progress_events.append((pct, txt)),
        )

    assert found == installed_target
    assert any(pct > 0 for pct, _ in progress_events)
    assert progress_events[-1][0] == 100


def test_32bit_windows_rejected_with_clear_turkish_error(tmp_path: Path):
    info = _win_info(tmp_path, is_64=False)
    with pytest.raises(RuntimeError, match="64-bit"):
        claude_setup.install_claude(info, log=lambda _: None)


def test_default_workdir_uses_the_new_name_and_preserves_existing_projects(tmp_path: Path):
    info = _win_info(tmp_path)
    documents = info.home / "Documents"
    previous = documents / "Evren Code"
    previous.mkdir(parents=True)
    assert claude_setup.default_workdir(info) == previous
    previous.rmdir()
    assert claude_setup.default_workdir(info) == documents / "TuranX Code"


def test_prepare_claude_onboarding_preserves_existing_and_recovers_corrupt(tmp_path: Path):
    info = _win_info(tmp_path)
    workdir = info.home / "Documents" / "Evren Code"
    workdir.mkdir(parents=True)
    cj = info.home / ".claude.json"

    # Case 1: existing valid JSON
    cj.write_text(json.dumps({"theme": "dark", "projects": {"other": {"foo": 1}}}), encoding="utf-8")
    claude_setup.prepare_claude_onboarding(info, workdir)
    data = json.loads(cj.read_text(encoding="utf-8"))
    assert data["theme"] == "dark"
    assert data["hasCompletedOnboarding"] is True
    assert data["projects"]["other"]["foo"] == 1
    assert data["projects"][str(workdir)]["hasTrustDialogAccepted"] is True

    # Case 2: corrupted JSON gets backed up to .claude.json.bak
    cj.write_text("{corrupt json...", encoding="utf-8")
    claude_setup.prepare_claude_onboarding(info, workdir)
    assert (info.home / ".claude.json.bak").is_file()
    recovered = json.loads(cj.read_text(encoding="utf-8"))
    assert recovered["hasCompletedOnboarding"] is True


def test_build_settings_powershell_fallback_and_git_bash_detection(tmp_path: Path):
    info = _win_info(tmp_path)
    model = {
        "id": "glm-5.3-thinking",
        "context_length": 200000,
        "default_max_output_tokens": 1024,
        "capabilities": {"tools": True, "thinking": True},
    }

    with mock.patch("core.platform_info.find_git_bash", return_value=None):
        p1 = claude_setup.build_settings(info, model)
    s1 = json.loads(p1.read_text(encoding="utf-8"))
    assert s1["env"]["CLAUDE_CODE_USE_POWERSHELL_TOOL"] == "1"
    assert "CLAUDE_CODE_GIT_BASH_PATH" not in s1["env"]
    assert s1["env"]["CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS"] == "1"
    # Thinking model max output tokens bumped to at least 4096
    assert int(s1["env"]["CLAUDE_CODE_MAX_OUTPUT_TOKENS"]) >= 4096

    fake_bash = Path("C:/Program Files/Git/bin/bash.exe")
    with mock.patch("core.platform_info.find_git_bash", return_value=fake_bash):
        p2 = claude_setup.build_settings(info, model)
    s2 = json.loads(p2.read_text(encoding="utf-8"))
    assert s2["env"]["CLAUDE_CODE_GIT_BASH_PATH"] == str(fake_bash)


def test_windows_launch_script_handles_quotes_and_pauses_on_failure(tmp_path: Path):
    info = _win_info(tmp_path)
    workdir = info.home / "Belgeler" / "Evren'in Klasörü"
    claude_bin = info.home / ".local" / "bin" / "claude.exe"
    settings = info.config_dir / "settings.json"
    script = claude_setup.write_windows_launch_script(
        info,
        claude=claude_bin,
        settings=settings,
        workdir=workdir,
        title="Evren Code — test",
        initial_prompt="ORTAM_KURULUMU.md dosyasını oku ve uygula",
    )
    body = script.read_text(encoding="utf-8-sig")
    assert "65001" in body
    assert "Evren''in Klasörü" in body
    assert "O''Neil" in body
    assert "Read-Host" in body
    assert "ORTAM_KURULUMU.md" in body



def test_session_neutralizes_credentials_that_would_outrank_the_evren_key(tmp_path):
    info = _win_info(tmp_path)
    with mock.patch("core.platform_info.find_git_bash", return_value=None):
        path = claude_setup.build_settings(info, {"id": "m", "capabilities": {}})
    settings = json.loads(path.read_text(encoding="utf-8"))
    for name in claude_setup.COMPETING_AUTH_VARS:
        assert settings["env"][name] == ""
    assert settings["apiKeyHelper"]

    script = claude_setup.write_windows_launch_script(info, Path("claude.exe"), path, tmp_path, "T")
    body = script.read_text(encoding="utf-8-sig")
    for name in claude_setup.COMPETING_AUTH_VARS:
        assert f"Remove-Item Env:{name}" in body
    assert body.index("Remove-Item Env:ANTHROPIC_API_KEY") < body.index("@toolArgs")


def test_unix_launch_runs_claude_without_competing_variables(tmp_path):
    info = pi.PlatformInfo(key="linux", label="Linux", arch="x86_64", native_arch="x64", is_64bit_os=True,
                           home=tmp_path, config_dir=tmp_path / "cfg", cache_dir=tmp_path / "cache",
                           install_dir=tmp_path / "inst", claude_dirs=())
    with mock.patch("core.claude_setup.prepare_claude_onboarding"), \
         mock.patch("core.claude_setup.ensure_workspace_guide"), \
         mock.patch("core.terminal.open_bash_line") as open_line:
        claude = tmp_path / "claude"
        claude_setup.launch(info, claude, tmp_path / "s.json", tmp_path / "w", "T")
    line = open_line.call_args.args[0]
    assert "env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN" in line
    assert line.index("env -u") < line.index(shlex.quote(str(claude)))


def test_anthropic_account_in_use_detects_console_and_subscription_logins(tmp_path):
    info = pi.PlatformInfo(key="linux", label="Linux", arch="x86_64", native_arch="x64", is_64bit_os=True,
                           home=tmp_path, config_dir=tmp_path / "cfg", cache_dir=tmp_path / "cache",
                           install_dir=tmp_path / "inst", claude_dirs=())
    with mock.patch.dict("os.environ", {}, clear=False) as env:
        env.pop("CLAUDE_CONFIG_DIR", None)
        assert claude_setup.anthropic_account_in_use(info) is None
        (tmp_path / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": "x"}}), encoding="utf-8")
        assert claude_setup.anthropic_account_in_use(info) == "subscription"
        (tmp_path / ".claude.json").write_text(json.dumps({"primaryApiKey": "sk-ant-gizli"}), encoding="utf-8")
        assert claude_setup.anthropic_account_in_use(info) == "api_key"
        (tmp_path / ".claude.json").unlink()
        cfg = tmp_path / ".claude"
        cfg.mkdir()
        (cfg / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"accessToken": "x"}}), encoding="utf-8")
        assert claude_setup.anthropic_account_in_use(info) == "subscription"


def test_saved_console_api_key_is_reported_but_subscription_login_is_not(tmp_path):
    info = pi.PlatformInfo(key="linux", label="Linux", arch="x86_64", native_arch="x64", is_64bit_os=True,
                           home=tmp_path, config_dir=tmp_path / "cfg", cache_dir=tmp_path / "cache",
                           install_dir=tmp_path / "inst", claude_dirs=())
    with mock.patch.dict("os.environ", {}, clear=False) as env:
        env.pop("CLAUDE_CONFIG_DIR", None)
        assert claude_setup.competing_credentials(info) == []
        (tmp_path / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": "x"}}), encoding="utf-8")
        assert claude_setup.competing_credentials(info) == []
        (tmp_path / ".claude.json").write_text(json.dumps({"primaryApiKey": "sk-ant-gizli"}), encoding="utf-8")
        issues = claude_setup.competing_credentials(info)
    assert len(issues) == 1 and "/logout" in issues[0] and "sk-ant" not in issues[0]
