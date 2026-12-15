"""Kullanım özeti: yalnız EVREN modelleriyle yapılan Claude Code kullanımı (yerel kayıtlardan)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from ... import ai_ecosystem, panel_status
from ..routes import Response, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer


@router.post("/api/usage-summary")
def usage_summary(server: "EvrenUiServer", payload: dict) -> Response:
    info = server.info
    stats = panel_status.usage_statistics(ai_ecosystem.claude_config_dir(info), catalog=panel_status.evren_model_ids(info))
    return 200, {"status": "ok", "usage": stats}
