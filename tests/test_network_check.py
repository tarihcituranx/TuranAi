"""Ağ testi: sonuçlar doğru sınıflanır, IP gizlenir, ağ olmadan da çöker gibi davranmaz."""
import socket
import ssl
from unittest import mock

from core import network_check as nc


class _Res:
    def __init__(self, status, location=""):
        self.status, self._loc = status, location

    def getheader(self, name):
        return self._loc if name == "Location" else None

    def read(self, n=-1):
        return b""


def _conn(res=None, exc=None):
    conn = mock.MagicMock()
    if exc:
        conn.request.side_effect = exc
    conn.getresponse.return_value = res
    return conn


def test_captive_portal_states():
    with mock.patch("http.client.HTTPConnection", return_value=_conn(_Res(204))):
        assert nc.captive_portal()["status"] == "ok"
    with mock.patch("http.client.HTTPConnection", return_value=_conn(_Res(302, "http://giris.yurt/"))):
        item = nc.captive_portal()
        assert item["status"] == "warn" and "giriş" in item["text"]
    with mock.patch("http.client.HTTPConnection", return_value=_conn(exc=OSError("ağ yok"))):
        assert nc.captive_portal()["status"] == "fail"


def test_ip_is_masked():
    assert nc._mask_ip("88.230.12.34") == "88.230.x.x"
    assert nc._mask_ip("2a02:ff0:1:2::1").startswith("2a02:ff0:")


def test_service_failures_are_explained():
    with mock.patch("socket.getaddrinfo", side_effect=socket.gaierror):
        assert "bulunamadı" in nc.service("X", "x.invalid", "/", "")["text"]
    with mock.patch("socket.getaddrinfo", return_value=[]), \
         mock.patch("http.client.HTTPSConnection", return_value=_conn(exc=ssl.SSLCertVerificationError())):
        assert "arasına" in nc.service("X", "x", "/", "")["text"]
    with mock.patch("socket.getaddrinfo", return_value=[]), \
         mock.patch("http.client.HTTPSConnection", return_value=_conn(_Res(401))):
        assert nc.service("X", "x", "/", "")["status"] == "ok"


def test_network_check_route_is_registered():
    import core.web.api.setup  # noqa: F401  (yolları kaydeder)
    from core.web.routes import router
    assert "/api/network-check" in router.paths
