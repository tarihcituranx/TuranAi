"""'Pencereyi büyüt' düğmesi büyütür, ikinci basışta eski boyuta döndürür."""
from types import SimpleNamespace

from core.web.api import system


class FakeWindow:
    def __init__(self):
        self.calls = []

    def maximize(self):
        self.calls.append("maximize")

    def restore(self):
        self.calls.append("restore")


def test_maximize_toggles():
    win = FakeWindow()
    server = SimpleNamespace(webview_window=win, window_maximized=False)
    assert system.maximize(server, {}) == (200, {"status": "ok", "maximized": True})
    assert system.maximize(server, {}) == (200, {"status": "ok", "maximized": False})
    assert win.calls == ["maximize", "restore"]


def test_maximize_without_window():
    server = SimpleNamespace(webview_window=None, window_maximized=False)
    assert system.maximize(server, {})[1]["status"] == "unavailable"


def test_linux_unmaximize_uses_gtk(monkeypatch):
    calls = []

    class GtkWin:
        def unmaximize(self):
            calls.append("unmaximize")

    import sys
    import types
    fake_glib = types.SimpleNamespace(idle_add=lambda fn: fn())
    monkeypatch.setitem(sys.modules, "gi.repository", types.SimpleNamespace(GLib=fake_glib))
    win = FakeWindow()
    win.native = types.SimpleNamespace(window=GtkWin())
    server = SimpleNamespace(webview_window=win, window_maximized=True)
    system.maximize(server, {})
    assert calls == ["unmaximize"] and win.calls == []
