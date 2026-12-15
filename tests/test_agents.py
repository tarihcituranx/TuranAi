"""Codex CLI ve OpenCode başlatıcıları: kullanıcının ayarlarına dokunmadan EVREN'e bağlanır."""
import json
from pathlib import Path
from unittest import mock

from core import agents, claude_setup, evren_api
from core.platform_info import PlatformInfo

MODEL = {"id": "qwen3.8-flash-next", "context_length": 262144, "default_max_output_tokens": 32768,
         "capabilities": {"tools": True}}


def _info(tmp_path: Path, key: str = "linux") -> PlatformInfo:
    return PlatformInfo(
        key=key, label=key, arch="x86_64", native_arch="x64", is_64bit_os=True, home=tmp_path,
        config_dir=tmp_path / "cfg", cache_dir=tmp_path / "cache", install_dir=tmp_path / "inst",
        claude_dirs=(),
    )


def test_codex_uses_command_line_provider_and_responses_api():
    argv = agents.codex_argv(Path("codex"), MODEL, "manual")
    joined = " ".join(argv)
    assert "model_provider=evren" in argv
    assert f'model_providers.evren.base_url="{evren_api.BASE}"' in argv
    assert 'model_providers.evren.env_key="EVREN_API_KEY"' in argv
    assert 'model_providers.evren.wire_api="responses"' in argv
    assert argv[argv.index("-m") + 1] == MODEL["id"]
    assert "model_context_window=262144" in argv
    assert joined.endswith("-s workspace-write -a on-request")


def test_codex_permission_modes():
    assert agents.codex_argv(Path("c"), MODEL, "plan")[-4:] == ["-s", "read-only", "-a", "on-request"]
    assert agents.codex_argv(Path("c"), MODEL, "bypassPermissions")[-1] == "--dangerously-bypass-approvals-and-sandbox"


def test_opencode_config_has_no_key_and_maps_permissions(tmp_path):
    other = {"id": "no-tools", "capabilities": {}}
    path = agents.write_opencode_config(_info(tmp_path), [MODEL, other], MODEL["id"], "plan")
    config = json.loads(path.read_text(encoding="utf-8"))
    provider = config["provider"]["evren"]
    assert provider["options"] == {"baseURL": evren_api.BASE, "apiKey": "{env:EVREN_API_KEY}"}
    assert list(provider["models"]) == [MODEL["id"]]
    assert provider["models"][MODEL["id"]]["limit"] == {"context": 262144, "output": 32768}
    assert config["model"] == f"evren/{MODEL['id']}"
    assert config["default_agent"] == "plan"
    assert config["permission"] == {"edit": "deny", "bash": "ask"}
    full = agents.opencode_config([MODEL], MODEL["id"], "bypassPermissions")
    assert full["permission"] == {"edit": "allow", "bash": "allow"} and "default_agent" not in full


def test_public_list_reports_installed_tools(tmp_path):
    with mock.patch.object(agents, "binaries", return_value={"claude": Path("c"), "codex": None, "opencode": Path("o")}):
        listed = {a["id"]: a for a in agents.public_list(_info(tmp_path))}
    assert listed["claude"]["installed"] and listed["opencode"]["installed"]
    assert not listed["codex"]["installed"] and listed["codex"]["install_link"] == "install-codex"
    assert "path" not in listed["opencode"]


def test_unix_session_reads_key_into_environment_only(tmp_path):
    info = _info(tmp_path)
    with mock.patch("core.terminal.open_bash_line") as opened:
        claude_setup.open_session(
            info, ["opencode", "--standalone"], tmp_path / "w", "T", "launch_opencode_manual",
            tool_name="OpenCode", exit_hint="/exit yazın", key_env="EVREN_API_KEY",
            env={"OPENCODE_CONFIG": "/x/oc.json"},
        )
    line = opened.call_args.args[0]
    assert 'export EVREN_API_KEY="$(' in line
    assert "-u ANTHROPIC_API_KEY" in line
    assert "OPENCODE_CONFIG=/x/oc.json opencode --standalone" in line


def test_windows_session_script_sets_key_from_reader(tmp_path):
    info = _info(tmp_path, "windows")
    with mock.patch("subprocess.Popen"), mock.patch("shutil.which", return_value=None):
        claude_setup.open_session(
            info, ["C:/codex.cmd", "-m", "x"], tmp_path / "w", "T", "launch_codex_manual",
            tool_name="Codex CLI", exit_hint="/quit yazın", key_env="EVREN_API_KEY",
        )
    body = (info.config_dir / "launch_codex_manual.ps1").read_text(encoding="utf-8-sig")
    assert "$env:EVREN_API_KEY = ((& " in body
    assert "read_key.ps1" in body or "-File" in body
    assert "Codex CLI beklenmedik" in body
    assert "/quit yazın" in body


def test_server_rejects_unknown_or_missing_agent(tmp_path):
    from core import ui_server
    from tests.test_ui_server import _test_info
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    with mock.patch("core.claude_setup.open_session") as opened, \
         mock.patch.object(agents, "binaries", return_value={"claude": None, "codex": None, "opencode": None}):
        assert srv.handle_post("/api/launch", {"agent": "aider"})[1]["status"] == "error"
        result = srv.handle_post("/api/launch", {"agent": "codex"})[1]
        assert result["status"] == "error" and "Codex CLI" in result["message"]
        opened.assert_not_called()
    assert srv.handle_post("/api/prefs", {"agent": "aider"})[1]["status"] == "error"
    assert srv.handle_post("/api/prefs", {"agent": "opencode"})[1]["prefs"]["agent"] == "opencode"
