from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import pytest

from core import evren_api, ui_server
from core import platform_info as pi


def _test_info(tmp_path: Path) -> pi.PlatformInfo:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    return pi.PlatformInfo(
        key="linux",
        label="Windows 11",
        arch="AMD64",
        native_arch="x64",
        is_64bit_os=True,
        home=home,
        config_dir=home / ".config" / "evren-code",
        cache_dir=home / ".cache" / "evren-code",
        install_dir=home / ".local" / "share" / "evren-code",
        claude_dirs=(home / ".local" / "bin",),
    )


def _api_call(base_url: str, path: str, token: str | None, method: str = "GET", body: dict | None = None):
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Evren-Token"] = token
    raw_body = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        raw_body = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base_url + path, data=raw_body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def test_ui_server_rejects_unauthenticated_api_requests_and_never_leaks_secret(tmp_path: Path):
    info = _test_info(tmp_path)
    secret = "evren_llm_secret_never_leak_999999"

    srv = ui_server.EvrenUiServer(info)
    srv.start()
    try:
        # 1. Missing token -> 403
        st_no_tok, _ = _api_call(srv.base_url, "/api/state", token=None)
        assert st_no_tok == 403

        # 2. Wrong token -> 403
        st_bad_tok, _ = _api_call(srv.base_url, "/api/state", token="wrong")
        assert st_bad_tok == 403

        # 3. Valid token -> 200 and state contains zero secret value
        with mock.patch("core.keystore.read_key", return_value=secret), \
             mock.patch("core.evren_api.list_models") as mlist:
            mlist.return_value = evren_api.ApiResult(
                200,
                {"data": [{"id": "glm-5.3", "task": "chat", "context_length": 200000, "capabilities": {"tools": True}}]},
            )
            st_ok, payload = _api_call(srv.base_url, "/api/state", token=srv.token)

        assert st_ok == 200
        dumped = json.dumps(payload)
        assert secret not in dumped
        assert payload["has_key"] is True
        assert payload["models"][0]["id"] == "glm-5.3"
    finally:
        srv.stop()


def test_ui_server_quota_uses_saved_key_and_only_returns_display_fields(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    saved_key = "evren_llm_saved_test_key"
    quota = evren_api.ApiResult(200, {
        "daily_remaining_tokens": 0, "remaining_cr": "0.0000", "internal": saved_key,
        "used_tokens": 250, "cap": 250, "window_minutes": 5, "reset_at": "2026-12-10T16:24:00Z",
    })
    srv.start()
    try:
        with mock.patch("core.keystore.read_key", return_value=saved_key), \
             mock.patch("core.evren_api.get_quota", return_value=quota) as get_quota:
            unauthorized, _ = _api_call(srv.base_url, "/api/quota", None, "POST", {})
            assert unauthorized == 403
            get_quota.assert_not_called()

            status, response = _api_call(srv.base_url, "/api/quota", srv.token, "POST", {})
            assert status == 200
            assert response["status"] == "ok"
            for field, value in quota.data.items():
                if field != "internal":
                    assert response["quota"][field] == value
            assert response["quota"]["daily_limit_tokens"] is None
            assert response["quota"]["model_concurrency_limit"] is None
            assert saved_key not in json.dumps(response)
            get_quota.assert_called_once_with(saved_key)
            assert _api_call(srv.base_url, "/api/quota", srv.token, "POST", {"model": "model-a"})[0] == 200
            get_quota.assert_called_with(saved_key, "model-a")
    finally:
        srv.stop()


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "fixture")), "DNS’te çözülemedi"),
        (urllib.error.URLError(TimeoutError("fixture")), "zamanında yanıt vermedi"),
    ],
)
def test_quota_reports_connection_failure_without_exposing_details(tmp_path, error, expected):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    with mock.patch("core.keystore.read_key", return_value="test-key"), \
         mock.patch("core.evren_api._OPENER.open", side_effect=error):
        _, result = srv.handle_post("/api/quota", {})
    assert result["status"] == "error"
    assert expected in result["message"]
    assert "fixture" not in result["message"]


def test_quick_state_routes_a_ready_installation_before_fetching_models(tmp_path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    srv.start()
    try:
        with mock.patch("core.keystore.read_key", return_value="fixture"), \
             mock.patch("core.platform_info.find_claude", return_value=Path("/fixture/claude")), \
             mock.patch("core.evren_api.list_models") as list_models:
            status, state = _api_call(srv.base_url, "/api/state?quick=1", srv.token)
            assert status == 200
            assert state["ready"] and state["models"] == []
            list_models.assert_not_called()
    finally:
        srv.stop()


def test_unsupported_permission_mode_is_rejected_before_launch(tmp_path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    with mock.patch("core.claude_setup.launch") as launch:
        _, result = srv.handle_post("/api/launch", {"permission_mode": "unexpected"})
        assert result["status"] == "error"
        launch.assert_not_called()


def test_model_details_distinguish_reported_and_named_parameters():
    caps = {"tools": True, "video": True, "max_videos_per_request": 1}
    models = ui_server._serialize_models([
        {"id": "a", "task": "chat", "capabilities": caps, "parameter_count": 7_000_000_000},
        {"id": "b", "task": "vision_chat", "capabilities": caps, "source_model": "org/example-30b-a3b"},
        {"id": "c-v4.1-flash", "task": "chat", "capabilities": caps},
        {"id": "ocr", "task": "ocr", "capabilities": caps},
    ])
    by_id = {model["id"]: model for model in models}
    assert set(by_id) == {"a", "b", "c-v4.1-flash"}
    assert by_id["a"]["parameter_count"] == 7_000_000_000
    assert not by_id["a"]["parameters_from_name"]
    assert by_id["b"]["parameter_count"] == 30_000_000_000
    assert by_id["b"]["parameters_from_name"]
    assert by_id["b"]["active_parameters_from_name"] == 3_000_000_000
    assert by_id["b"]["capabilities"]["max_videos_per_request"] == 1
    assert by_id["c-v4.1-flash"]["parameter_count"] is None


def test_saved_key_requires_session_token_and_fresh_os_authentication(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    saved_key = "evren_llm_saved_test_key"
    route = "/api/reveal-key"
    srv.start()
    try:
        with mock.patch("core.platform_auth.verify_password", side_effect=[False, True, True]) as verify, \
             mock.patch("core.keystore.read_key", return_value=saved_key) as read_key:
            assert _api_call(srv.base_url, route, None, "POST", {"password": "test"})[0] == 403
            _, empty = _api_call(srv.base_url, route, srv.token, "POST", {})
            assert empty["status"] == "error"
            verify.assert_not_called()

            _, denied = _api_call(srv.base_url, route, srv.token, "POST", {"password": "wrong"})
            assert denied["status"] == "error"
            assert saved_key not in json.dumps(denied)
            _, throttled = _api_call(srv.base_url, route, srv.token, "POST", {"password": "test"})
            assert throttled["status"] == "error"
            read_key.assert_not_called()
            verify.assert_called_once_with("linux", "wrong")

            srv.key_auth_retry_at = 0.0
            for _ in range(2):
                _, revealed = _api_call(srv.base_url, route, srv.token, "POST", {"password": "test"})
                assert revealed == {"status": "ok", "key": saved_key}
            assert verify.call_count == 3
            assert read_key.call_count == 2
    finally:
        srv.stop()


def test_ui_server_verify_key_handles_terms_flow_and_saves_key(tmp_path: Path):
    info = _test_info(tmp_path)
    secret = "evren_llm_valid_test_key_123456789"
    saved_holder: dict[str, str] = {}

    def fake_save(inf, k):
        saved_holder["key"] = k
        return "Test Kasası"

    srv = ui_server.EvrenUiServer(info)
    srv.start()
    try:
        # Step A: Terms required
        with mock.patch("core.evren_api.list_models", return_value=evren_api.ApiResult(403, {"error": {"code": "terms"}})), \
             mock.patch("core.evren_api.terms_status", return_value=evren_api.ApiResult(200, {"current_version": 3, "accepted": False})), \
             mock.patch("core.evren_api.terms_text", return_value=evren_api.ApiResult(200, {"version": 3, "content": "EVREN Kullanim Sartlari Metni"})):
            st1, r1 = _api_call(srv.base_url, "/api/verify-key", srv.token, "POST", {"key": secret})

        assert st1 == 200
        assert r1["status"] == "terms_required"
        assert r1["terms_version"] == 3
        assert "Kullanim Sartlari" in r1["terms_content"]
        assert secret not in json.dumps(r1)

        # Step B: Accept terms -> saves key and returns models without exposing key
        with mock.patch("core.evren_api.accept_terms", return_value=evren_api.ApiResult(200, {"accepted": True})), \
             mock.patch("core.evren_api.list_models", return_value=evren_api.ApiResult(200, {"data": [{"id": "deepseek-v4.1-flash", "task": "chat", "context_length": 128000, "capabilities": {"tools": True}}]})), \
             mock.patch("core.keystore.save_key", side_effect=fake_save):
            st2, r2 = _api_call(srv.base_url, "/api/accept-terms", srv.token, "POST", {"version": 3, "agreed": True})

        assert st2 == 200
        assert r2["status"] == "ok"
        assert saved_holder["key"] == secret
        assert r2["models"][0]["id"] == "deepseek-v4.1-flash"
        assert secret not in json.dumps(r2)
    finally:
        srv.stop()


def test_permission_preference_survives_a_new_server_instance(tmp_path: Path):
    info = _test_info(tmp_path)
    srv = ui_server.EvrenUiServer(info)
    _, result = srv.handle_post("/api/prefs", {"permission_mode": "plan", "remember_permission": True})
    assert result["status"] == "ok"
    assert result["prefs"]["permission_mode"] == "plan"
    assert result["prefs"]["remember_permission"] is True

    # Arayüz her açılışta yeni (rastgele portlu) bir sunucu başlatır; seçim
    # ayar klasöründen geri okunmalıdır.
    restarted = ui_server.EvrenUiServer(info)
    assert restarted.prefs.snapshot()["permission_mode"] == "plan"
    assert restarted.prefs.snapshot()["remember_permission"] is True


def test_legacy_full_access_preference_opens_in_manual_mode(tmp_path: Path):
    info = _test_info(tmp_path)
    info.config_dir.mkdir(parents=True)
    (info.config_dir / "ui_prefs.json").write_text(
        json.dumps({"permission_mode": "bypassPermissions", "remember_permission": True}), encoding="utf-8"
    )
    srv = ui_server.EvrenUiServer(info)
    assert srv.prefs.snapshot()["permission_mode"] == "manual"
    assert srv.prefs.snapshot()["remember_permission"] is True


def test_full_access_cannot_be_saved_as_a_preference(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    assert srv.prefs.update(permission_mode="plan")["permission_mode"] == "plan"
    _, result = srv.handle_post("/api/prefs", {"permission_mode": "bypassPermissions", "remember_permission": True})
    assert result["status"] == "ok"
    assert result["prefs"]["permission_mode"] == "manual"
    assert json.loads(srv.prefs.path.read_text(encoding="utf-8"))["permission_mode"] == "manual"


@pytest.mark.parametrize("agent_id", ["claude", "codex", "opencode"])
def test_explicit_full_access_launch_does_not_save_the_mode(tmp_path: Path, agent_id: str):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    assert srv.prefs.update(permission_mode="plan")["permission_mode"] == "plan"
    model = {"id": "fixture"}
    binary = tmp_path / agent_id
    with mock.patch.object(srv, "pick_model", return_value=model), \
         mock.patch.object(srv, "ecosystem_report"), \
         mock.patch("core.platform_info.find_claude", return_value=binary), \
         mock.patch("core.claude_setup.build_settings"), \
         mock.patch("core.claude_setup.launch") as launch_claude, \
         mock.patch("core.claude_setup.open_session") as launch_other, \
         mock.patch("core.claude_setup.competing_credentials", return_value=[]), \
         mock.patch("core.agents.binaries", return_value={agent_id: binary}), \
         mock.patch("core.agents.codex_argv") as codex_argv, \
         mock.patch("core.agents.write_opencode_config") as opencode_config:
        code, result = srv.handle_post("/api/launch", {
            "agent": agent_id,
            "permission_mode": "bypassPermissions",
            "workdir": str(tmp_path),
        })
    assert code == 200 and result["status"] == "ok"
    if agent_id == "claude":
        assert launch_claude.call_args.kwargs["permission_mode"] == "bypassPermissions"
    else:
        assert launch_other.call_count == 1
        config = codex_argv if agent_id == "codex" else opencode_config
        assert config.call_args.args[-1] == "bypassPermissions"
    assert json.loads(srv.prefs.path.read_text(encoding="utf-8"))["permission_mode"] == "manual"


def test_invalid_permission_preference_is_rejected_and_not_saved(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    _, result = srv.handle_post("/api/prefs", {"permission_mode": "unexpected"})
    assert result["status"] == "error"
    assert srv.prefs.snapshot()["permission_mode"] == "manual"
    assert not srv.prefs.path.exists()


def test_model_list_is_cached_on_disk_and_used_at_startup(tmp_path, monkeypatch):
    """Açılışta EVREN beklenmeden son model listesi diskten gösterilir."""
    info = _test_info(tmp_path)
    raw = [{"id": "m1", "context_length": 1000, "capabilities": {"tools": True}}]
    srv = ui_server.EvrenUiServer(info)
    srv.set_models(raw)
    srv._save_models_cache(raw)

    restarted = ui_server.EvrenUiServer(info)
    assert restarted._load_models_cache()
    assert [m["id"] for m in restarted.public_models()] == [m["id"] for m in srv.public_models()]


def test_corrupt_model_cache_is_ignored(tmp_path):
    info = _test_info(tmp_path)
    info.config_dir.mkdir(parents=True, exist_ok=True)
    (info.config_dir / "models-cache.json").write_text("{bozuk", encoding="utf-8")
    srv = ui_server.EvrenUiServer(info)
    assert not srv._load_models_cache()
    assert srv.public_models() == []


def test_model_and_workdir_survive_a_new_server_instance(tmp_path: Path):
    """Seçilen model ve çalışma klasörü yeni sürümde/açılışta korunur."""
    info = _test_info(tmp_path)
    folder = tmp_path / "proje"
    folder.mkdir()
    srv = ui_server.EvrenUiServer(info)
    _, result = srv.handle_post("/api/prefs", {"model_id": "glm-5.3"})
    assert result["status"] == "ok"
    srv.prefs.update(workdir=str(folder))

    restarted = ui_server.EvrenUiServer(info)
    assert restarted.prefs.snapshot()["model_id"] == "glm-5.3"
    assert restarted.workdir == folder


def test_saved_workdir_that_no_longer_exists_falls_back_to_default(tmp_path: Path):
    info = _test_info(tmp_path)
    srv = ui_server.EvrenUiServer(info)
    default = srv.workdir
    srv.prefs.update(workdir=str(tmp_path / "silindi"))
    assert ui_server.EvrenUiServer(info).workdir == default


def test_bad_model_preference_is_rejected(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    _, result = srv.handle_post("/api/prefs", {"model_id": 5})
    assert result["status"] == "error"


def test_delete_key_requires_confirmation_and_removes_saved_key(tmp_path: Path):
    info = _test_info(tmp_path)
    srv = ui_server.EvrenUiServer(info)
    srv.start()
    try:
        with mock.patch("core.keystore.delete_key") as delete_key, \
             mock.patch("core.keystore.read_key", return_value=None):
            _, refused = _api_call(srv.base_url, "/api/delete-key", srv.token, "POST", {})
            assert refused["status"] == "error"
            delete_key.assert_not_called()

            srv.pending_key = "evren_llm_pending"
            status, done = _api_call(srv.base_url, "/api/delete-key", srv.token, "POST", {"confirm": True})
            assert status == 200 and done == {"status": "ok"}
            delete_key.assert_called_once_with(info)
            assert srv.pending_key is None

        with mock.patch("core.keystore.delete_key"), \
             mock.patch("core.keystore.read_key", return_value="evren_llm_left"):
            _, left = _api_call(srv.base_url, "/api/delete-key", srv.token, "POST", {"confirm": True})
            assert left["status"] == "error"
            assert "evren_llm_left" not in json.dumps(left)
    finally:
        srv.stop()
