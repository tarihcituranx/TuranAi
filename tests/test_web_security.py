"""Yerel arayüz sunucusunun güvenlik önlemleri ve girdi denetimleri."""
from __future__ import annotations

import http.client
import json
from pathlib import Path
from unittest import mock

import pytest

from core import ui_server
from core.web import routes, validate
from tests.test_ui_server import _test_info


@pytest.fixture()
def server(tmp_path: Path):
    srv = ui_server.EvrenUiServer(_test_info(tmp_path))
    srv.start()
    try:
        yield srv
    finally:
        srv.stop()


def _request(srv, method: str, path: str, headers: dict | None = None, body: dict | None = None):
    conn = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=10)
    raw = json.dumps(body).encode() if body is not None else None
    sent = {"Host": f"127.0.0.1:{srv.port}", **(headers or {})}
    if raw is not None:
        sent["Content-Type"] = "application/json"
    conn.request(method, path, body=raw, headers=sent)
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response, data


def test_foreign_host_header_is_rejected(server):
    """DNS yeniden bağlama: başka bir alan adı üzerinden gelen istek reddedilir."""
    response, _ = _request(server, "GET", "/api/ping", {"Host": "evil.example:80", "X-Evren-Token": server.token})
    assert response.status == 421


def test_cross_site_origin_cannot_call_api_even_with_token(server):
    response, _ = _request(server, "POST", "/api/prefs",
                           {"Origin": "https://evil.example", "X-Evren-Token": server.token}, {})
    assert response.status == 403


def test_same_origin_post_is_accepted(server):
    response, _ = _request(server, "POST", "/api/ping-unknown",
                           {"Origin": f"http://127.0.0.1:{server.port}", "X-Evren-Token": server.token}, {})
    assert response.status == 404


def test_html_has_security_headers(server):
    response, body = _request(server, "GET", f"/?t={server.token}")
    assert response.status == 200
    csp = response.getheader("Content-Security-Policy")
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert response.getheader("X-Frame-Options") == "DENY"
    assert response.getheader("X-Content-Type-Options") == "nosniff"
    assert server.token.encode() in body


@pytest.mark.parametrize("path", [
    "/assets/../core/ui_server.py",
    "/assets/%2e%2e/VERSION",
    "/assets/..%2f..%2fVERSION",
    "/../VERSION.js",
    "/js/..%2f..%2fcore%2fui_server.py.js",
])
def test_static_files_cannot_escape_their_folder(server, path):
    response, _ = _request(server, "GET", path)
    assert response.status == 404


def test_unknown_link_kind_is_refused(server):
    with mock.patch("webbrowser.open") as opened:
        _, result = server.handle_post("/api/open-url", {"kind": "javascript:alert(1)"})
    assert result["status"] == "error"
    opened.assert_not_called()


def test_relative_or_missing_workdir_is_refused(server, tmp_path):
    with mock.patch("core.platform_info.find_claude", return_value=Path("/fixture/claude")), \
         mock.patch.object(server, "pick_model", return_value={"id": "m"}), \
         mock.patch("core.claude_setup.launch") as launch:
        for bad in ("relative/dir", str(tmp_path / "yok" / "ic-ice"), "/tmp/\x00x"):
            _, result = server.handle_post("/api/launch", {"workdir": bad})
            assert result["status"] == "error", bad
    launch.assert_not_called()


def test_requested_unknown_model_is_not_silently_replaced(server):
    server.set_models([
        {"id": "first", "task": "chat", "context_length": 1000, "capabilities": {"tools": True}},
    ])
    assert server.pick_model("first")["id"] == "first"
    assert server.pick_model("") ["id"] == "first"
    assert server.pick_model("missing") is None


def test_install_tools_rejects_unknown_tool_ids(server):
    _, result = server.handle_post("/api/install-tools", {"mode": "auto", "tools": ["rm -rf /"]})
    assert result["status"] == "error"
    _, result = server.handle_post("/api/install-tools", {"mode": "auto", "tools": "git"})
    assert result["status"] == "error"


def test_accept_terms_tolerates_bad_version(server):
    server.pending_key = "evren_llm_x"
    with mock.patch("core.evren_api.accept_terms") as accept:
        accept.return_value.ok = False
        _, result = server.handle_post("/api/accept-terms", {"agreed": True, "version": "abc"})
    assert result["status"] == "error"
    accept.assert_called_once_with("evren_llm_x", 1)


def test_cancel_terms_forgets_pending_key(server):
    server.pending_key = "evren_llm_x"
    server.handle_post("/api/cancel-terms", {})
    assert server.pending_key is None


def test_every_route_is_registered_once():
    expected = {
        "/api/accept-terms", "/api/cancel-terms", "/api/check-update", "/api/clipboard", "/api/delete-key", "/api/doctor",
        "/api/error-log", "/api/error-log/clear", "/api/error-log/client", "/api/error-log/report-issue", "/api/error-log/settings",
        "/api/export-history", "/api/install-tools", "/api/launch", "/api/network-check", "/api/network-quick", "/api/report-detection", "/api/open-url",
        "/api/pick-folder", "/api/prefs", "/api/quota", "/api/reveal-key", "/api/start-install",
        "/api/sync-skills", "/api/terms-requirement", "/api/usage-summary", "/api/verify-key",
    }
    assert set(routes.router.paths) == expected


def test_validate_helpers():
    assert validate.positive_int("3") == 3
    assert validate.positive_int(True) == 1
    assert validate.positive_int(-5) == 1
    assert validate.string_list(["a", "b"]) == ["a", "b"]
    assert validate.string_list("ab") is None
    assert validate.string_list(["a", 1]) is None


def test_api_key_is_not_forwarded_on_redirect():
    """Sunucu yönlendirse bile anahtar yeni adrese gönderilmez."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from core import evren_api

    seen = []

    class Redirector(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            seen.append((self.path, self.headers.get("X-API-Key")))
            if self.path == "/v1/models":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/stolen")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()

    httpd = HTTPServer(("127.0.0.1", 0), Redirector)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with mock.patch.object(evren_api, "BASE", f"http://127.0.0.1:{httpd.server_port}/v1"):
            result = evren_api.list_models("evren_llm_secret")
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert result.status == 302 and not result.ok
    assert [path for path, _ in seen] == ["/v1/models"]


def test_verify_key_shows_terms_even_if_models_error_code_differs(server):
    """EVREN /models farklı bir 403 kodu dönse bile şart onayı eksikse onay ekranı açılır."""
    from core import evren_api, keystore

    repo_key = "evren_llm_test_key_123456789"
    with mock.patch("core.evren_api.list_models", return_value=evren_api.ApiResult(403, {"error": {"code": "forbidden"}})), \
         mock.patch("core.evren_api.terms_status", return_value=evren_api.ApiResult(200, {"current_version": 2, "accepted": False})), \
         mock.patch("core.evren_api.terms_text", return_value=evren_api.ApiResult(200, {"version": 2, "content": "Şartlar metni"})), \
         mock.patch.object(keystore, "looks_like_key", return_value=True):
        _, result = server.handle_post("/api/verify-key", {"key": repo_key})
    assert result["status"] == "terms_required"
    assert result["terms_version"] == 2
    assert result["terms_content"] == "Şartlar metni"
    assert server.pending_key == repo_key


def test_saved_key_without_terms_acceptance_prompts_and_accepts(server):
    """Önceden kayıtlı anahtar şart onayı olmadan kullanılamıyorsa onay akışı yine çalışır."""
    from core import evren_api

    repo_key = "evren_llm_saved_key_123456789"
    saved = {}
    with mock.patch("core.evren_api.terms_status", return_value=evren_api.ApiResult(200, {"current_version": 3, "accepted": False})), \
         mock.patch("core.evren_api.terms_text", return_value=evren_api.ApiResult(200, {"version": 3, "content": "Güncel şartlar"})), \
         mock.patch("core.keystore.read_key", return_value=repo_key):
        _, prompted = server.handle_post("/api/terms-requirement", {})
    assert prompted["status"] == "terms_required"
    assert prompted["terms_version"] == 3
    assert server.pending_key == repo_key

    def fake_save(info, key):
        saved["key"] = key
        return "Test Kasası"

    with mock.patch("core.evren_api.accept_terms", return_value=evren_api.ApiResult(200, {"accepted_version": 3})), \
         mock.patch("core.evren_api.list_models", return_value=evren_api.ApiResult(200, {"data": [{"id": "m1", "task": "chat", "context_length": 1000, "capabilities": {"tools": True}}]})), \
         mock.patch("core.keystore.save_key", side_effect=fake_save):
        _, accepted = server.handle_post("/api/accept-terms", {"agreed": True, "version": 3})
    assert accepted["status"] == "ok"
    assert saved["key"] == repo_key
    assert server.pending_key is None


def test_accept_terms_refreshes_stale_version_once(server):
    """EVREN şart sürümünü yenilemişse güncel sürüm otomatik alınıp bir kez daha denenir."""
    from core import evren_api

    server.pending_key = "evren_llm_x"
    calls = []

    def fake_accept(key, version):
        calls.append(version)
        if version == 1:
            return evren_api.ApiResult(400, {"error": {"code": "termsVersion"}})
        return evren_api.ApiResult(200, {"accepted_version": 2})

    with mock.patch("core.evren_api.accept_terms", side_effect=fake_accept), \
         mock.patch("core.evren_api.terms_text", return_value=evren_api.ApiResult(200, {"version": 2, "content": "Yeni şartlar"})), \
         mock.patch("core.evren_api.list_models", return_value=evren_api.ApiResult(200, {"data": []})), \
         mock.patch("core.keystore.save_key", return_value="Test Kasası"):
        _, result = server.handle_post("/api/accept-terms", {"agreed": True, "version": 1})
    assert result["status"] == "ok"
    assert calls == [1, 2]
