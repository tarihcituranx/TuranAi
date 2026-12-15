"""Yerel HTTP katmanı: güvenlik denetimleri, statik dosyalar ve `/api/` yönlendirmesi.

Güvenlik önlemleri:
- Sunucu yalnız `127.0.0.1` adresini dinler.
- Her açılışta üretilen rastgele oturum anahtarı olmadan `/api/` çağrılamaz.
- `Host` başlığı denetlenir (DNS yeniden bağlama saldırısına karşı).
- `Origin` başlığı varsa yalnız kendi adresimiz kabul edilir (siteler arası istek sahteciliğine karşı).
- Sayfa başka sitelerin içine gömülemez, tarayıcı içerik türünü tahmin etmez,
  sayfa yalnız kendi betiklerini çalıştırabilir (CSP).
- İstek gövdesi 64 KB ile sınırlıdır ve JSON olmak zorundadır.
"""
from __future__ import annotations

import json
import mimetypes
import secrets
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import error_log

if TYPE_CHECKING:
    from ..ui_server import EvrenUiServer

MAX_BODY = 64 * 1024
TOKEN_HEADER = "X-Evren-Token"
TOKEN_PLACEHOLDER = "__EVREN_SESSION_TOKEN__"

CONTENT_SECURITY_POLICY = "; ".join((
    "default-src 'none'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-ancestors 'none'",
))

_STATIC_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".woff2": "font/woff2",
}


def _safe_child(root: Path, relative: str) -> Path | None:
    """`root` altındaki dosyayı döndürür; dışarı çıkan yolları reddeder."""
    if not relative or "\x00" in relative or "\\" in relative:
        return None
    root = root.resolve()
    path = (root / relative).resolve()
    return path if path.is_file() and path.is_relative_to(root) else None


def make_handler(server: "EvrenUiServer") -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "TuranXCode"
        sys_version = ""

        def log_message(self, fmt: str, *args: Any) -> None:
            return

        # ---------- Yanıtlar ----------

        def _send(self, code: int, raw: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
            self.end_headers()
            self.wfile.write(raw)

        def _send_json(self, code: int, data: dict) -> None:
            self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _send_text(self, code: int, text: str) -> None:
            self._send(code, text.encode("utf-8"), "text/plain; charset=utf-8")

        # ---------- Denetimler ----------

        def _token_matches(self, candidate: str) -> bool:
            return bool(candidate) and secrets.compare_digest(
                candidate.encode("utf-8", "replace"), server.token.encode("ascii"),
            )

        def _host_allowed(self) -> bool:
            host = (self.headers.get("Host") or "").strip().lower()
            return host in {f"127.0.0.1:{server.port}", f"localhost:{server.port}"}

        def _origin_allowed(self) -> bool:
            origin = self.headers.get("Origin")
            if origin is None:  # Aynı kaynaktan yapılan GET isteklerinde tarayıcı Origin göndermeyebilir.
                return True
            return origin.lower() in {f"http://127.0.0.1:{server.port}", f"http://localhost:{server.port}"}

        def _api_allowed(self) -> bool:
            return self._origin_allowed() and self._token_matches(self.headers.get(TOKEN_HEADER, ""))

        # ---------- GET ----------

        def do_GET(self) -> None:
            if not self._host_allowed():
                self._send_text(HTTPStatus.MISDIRECTED_REQUEST, "Geçersiz adres.")
                return
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path

            if route == "/":
                query = urllib.parse.parse_qs(parsed.query)
                if not self._token_matches((query.get("t") or [""])[0]):
                    self._send_text(HTTPStatus.FORBIDDEN, "Yetkisiz yerel oturum.")
                    return
                html = (server.ui_dir / "index.html").read_text(encoding="utf-8")
                self._send(HTTPStatus.OK, html.replace(TOKEN_PLACEHOLDER, server.token).encode("utf-8"),
                           "text/html; charset=utf-8")
                return

            if route.startswith("/assets/"):
                self._send_static(server.assets_dir, route[len("/assets/"):])
                return

            if route.startswith("/api/"):
                if not self._api_allowed():
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                    return
                server.touch()
                try:
                    code, body = server.handle_get(route, urllib.parse.parse_qs(parsed.query))
                except Exception as exc:  # noqa: BLE001
                    error_log.record("sunucu", str(exc), exc, f"GET {route}")
                    code, body = 500, {"status": "error", "message": "İşlem tamamlanamadı."}
                self._send_json(code, body)
                return

            if Path(route).suffix in _STATIC_TYPES:
                self._send_static(server.ui_dir, route.lstrip("/"))
                return

            self._send_text(HTTPStatus.NOT_FOUND, "Bulunamadı.")

        def _send_static(self, root: Path, relative: str) -> None:
            path = _safe_child(root, urllib.parse.unquote(relative))
            if path is None:
                self._send_text(HTTPStatus.NOT_FOUND, "Bulunamadı.")
                return
            ctype = _STATIC_TYPES.get(path.suffix) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            self._send(HTTPStatus.OK, path.read_bytes(), ctype)

        # ---------- POST ----------

        def do_POST(self) -> None:
            route = urllib.parse.urlsplit(self.path).path
            if not self._host_allowed() or not route.startswith("/api/") or not self._api_allowed():
                self.close_connection = True
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.close_connection = True
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "invalid_length"})
                return
            if length and self.headers.get_content_type() != "application/json":
                self.close_connection = True
                self._send_json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "json_required"})
                return
            server.touch()
            raw = self.rfile.read(length) if length else b""
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, RecursionError):
                payload = None
            if not isinstance(payload, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid_json"})
                return
            try:
                code, body = server.handle_post(route, payload)
            except Exception as exc:  # noqa: BLE001
                error_log.record("sunucu", str(exc), exc, f"POST {route}")
                code, body = 500, {"status": "error", "message": "İşlem tamamlanamadı."}
            self._send_json(code, body)

    return Handler
