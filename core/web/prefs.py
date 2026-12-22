"""Kalıcı arayüz tercihleri.

Arayüz her açılışta rastgele bir yerel portta sunulduğu için tarayıcı deposu
(localStorage) oturumlar arasında korunmaz. Bu yüzden oturum izni gibi seçimler
kullanıcının ayar klasöründeki `ui_prefs.json` dosyasında tutulur.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from .. import agents, claude_setup

DEFAULTS: dict[str, Any] = {
    "permission_mode": "manual",
    "remember_permission": True,
    "model_id": None,
    # Son kullanılan kod asistanı (claude, codex, opencode).
    "agent": "claude",
    "workdir": None,
    # İsteğe bağlı yerel hata kaydı; varsayılan kapalı.
    "error_log": False,
}


class PrefsStore:
    def __init__(self, config_dir: Path) -> None:
        self.path = config_dir / "ui_prefs.json"
        self._lock = threading.Lock()
        self._values = self._read()

    def _read(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        values = dict(DEFAULTS)
        mode = raw.get("permission_mode")
        if isinstance(mode, str) and mode in claude_setup.PERMISSION_MODES and mode != "bypassPermissions":
            values["permission_mode"] = mode
        if isinstance(raw.get("remember_permission"), bool):
            values["remember_permission"] = raw["remember_permission"]
        if raw.get("agent") in agents.AGENTS:
            values["agent"] = raw["agent"]
        model = raw.get("model_id")
        if isinstance(model, str) and 0 < len(model) <= 200:
            values["model_id"] = model
        if isinstance(raw.get("error_log"), bool):
            values["error_log"] = raw["error_log"]
        workdir = raw.get("workdir")
        if isinstance(workdir, str) and Path(workdir).is_absolute():
            values["workdir"] = workdir
        return values

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._values)

    def update(self, **changes: Any) -> dict[str, Any] | None:
        """Değişiklikleri yazar; dosya yazılamazsa `None` döner ve bellekteki değerler korunur."""
        with self._lock:
            updated = {**self._values, **changes}
            if updated["permission_mode"] == "bypassPermissions":
                updated["permission_mode"] = DEFAULTS["permission_mode"]
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + ".tmp")
                tmp.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
                os.replace(tmp, self.path)
            except OSError:
                return None
            self._values = updated
            return dict(updated)
