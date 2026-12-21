"""Claude Code oturumu, çalışma klasörü, tercihler ve kota uç noktaları."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ... import agents, claude_setup, evren_api, keystore, panel_status
from ... import platform_info as pi
from .. import dialogs, validate
from ..routes import Response, error, router

if TYPE_CHECKING:
    from ...ui_server import EvrenUiServer

QUOTA_FIELDS = (
    "daily_remaining_tokens", "daily_limit_tokens", "daily_used_tokens", "daily_reset_at",
    "remaining_cr", "held_cr", "used_tokens", "cap", "window_minutes", "reset_at",
    "usage_ratio", "level", "concurrent_requests", "concurrency_limit", "model",
    "model_concurrent_requests", "model_concurrency_limit", "fair_share_active",
)

INVALID_WORKDIR = "Çalışma klasörü geçersiz. Var olan bir klasör seçin."


def quota_error(result: evren_api.ApiResult) -> str:
    if result.network_kind == "dns":
        return "EVREN API adresi DNS’te çözülemedi. Kota sorgusu EVREN’e ulaşmadı."
    if result.network_kind == "timeout":
        return "EVREN API zamanında yanıt vermedi. Kotayı biraz sonra yeniden yenileyin."
    if result.network_kind == "connection":
        return "EVREN API bağlantısı kurulamadı."
    if result.status == 401:
        return "EVREN API anahtarını doğrulayamadı. Bağlantı anahtarınızı kontrol edin."
    if result.status == 403 and result.code == "terms":
        return "EVREN, kota sorgusu için güncel kullanım şartlarının kabul edilmesini istiyor."
    if result.status == 403:
        return "EVREN kota sorgusuna erişim vermedi (HTTP 403)."
    if result.status == 429:
        return "EVREN kota sorgusunu geçici olarak sınırladı (HTTP 429). Biraz sonra yeniden deneyin."
    if result.status in (502, 503, 504):
        return "EVREN şu an yoğun ya da bakımda. Kotayı biraz sonra yeniden yenileyin."
    return "EVREN kotası alınamadı. Biraz sonra yeniden deneyin."


@router.post("/api/launch")
def launch(server: "EvrenUiServer", payload: dict) -> Response:
    mode = payload.get("permission_mode", "manual")
    if not isinstance(mode, str) or mode not in claude_setup.PERMISSION_MODES:
        return error("Geçerli bir izin modu seçin.")
    agent_id = payload.get("agent", agents.DEFAULT)
    if agent_id not in agents.AGENTS:
        return error("Geçerli bir kod asistanı seçin.")
    if agent_id != "claude":
        return _launch_other(server, payload, agent_id, mode)
    claude_bin = pi.find_claude(server.info)
    if not claude_bin:
        return error("Claude Code bulunamadı. Kurulum adımını yeniden çalıştırın.")
    model = server.pick_model(payload.get("model_id"))
    if not model:
        return error("Seçilen model bulunamadı. Model listesini yenileyip tekrar seçin.")
    workdir = validate.workdir(payload.get("workdir"), server.workdir)
    if workdir is None:
        return error(INVALID_WORKDIR)
    server.workdir = workdir
    skills = server.ecosystem_report()
    claude_setup.launch(
        server.info, claude_bin, claude_setup.build_settings(server.info, model), workdir,
        f"TuranX Code — {model['id']}", synced_skills=skills.all_claude_skills, permission_mode=mode,
    )
    # Son kullanılan model, klasör ve (hatırla açıksa) izin bir sonraki açılışta geri gelir.
    remembered = {"model_id": model["id"], "workdir": str(workdir), "agent": "claude"}
    if server.prefs.snapshot().get("remember_permission"):
        remembered["permission_mode"] = mode
    server.prefs.update(**remembered)
    warnings = claude_setup.competing_credentials(server.info)
    return 200, {"status": "ok", "warnings": warnings} if warnings else {"status": "ok"}


def _launch_other(server: "EvrenUiServer", payload: dict, agent_id: str, mode: str) -> Response:
    """Codex CLI ya da OpenCode'u EVREN'e bağlı olarak yeni bir terminalde açar."""
    agent = agents.AGENTS[agent_id]
    binary = agents.binaries(server.info)[agent_id]
    if binary is None:
        return error(f"{agent.label} bu bilgisayarda bulunamadı. Önce kurun, sonra listeyi yenileyin.")
    model = server.pick_model(payload.get("model_id"))
    if not model:
        return error("Seçilen model bulunamadı. Model listesini yenileyip tekrar seçin.")
    workdir = validate.workdir(payload.get("workdir"), server.workdir)
    if workdir is None:
        return error(INVALID_WORKDIR)
    server.workdir = workdir
    title = f"TuranX Code — {agent.label} — {model['id']}"
    if agent_id == "codex":
        argv, env = agents.codex_argv(binary, model, mode), None
    else:
        config = agents.write_opencode_config(server.info, server.public_models(), model["id"], mode)
        argv, env = agents.opencode_argv(binary), {"OPENCODE_CONFIG": str(config)}
    claude_setup.open_session(
        server.info, argv, workdir, title, f"launch_{agent_id}_{mode}",
        tool_name=agent.label, exit_hint=agent.exit_hint, key_env=agents.KEY_ENV, env=env,
    )
    remembered = {"model_id": model["id"], "workdir": str(workdir), "agent": agent_id}
    if server.prefs.snapshot().get("remember_permission"):
        remembered["permission_mode"] = mode
    server.prefs.update(**remembered)
    return 200, {"status": "ok"}


@router.post("/api/pick-folder")
def pick_folder(server: "EvrenUiServer", payload: dict) -> Response:
    current = validate.workdir(payload.get("current"), server.workdir)
    initial = current if current and current.is_dir() else server.workdir
    picked = dialogs.pick_folder(server.info, server.webview_window, initial, "Çalışma klasörünü seçin")
    if picked:
        server.workdir = Path(picked)
        server.prefs.update(workdir=str(server.workdir))
    return 200, {"path": picked}


@router.post("/api/prefs")
def prefs(server: "EvrenUiServer", payload: dict) -> Response:
    mode = payload.get("permission_mode")
    remember = payload.get("remember_permission")
    model_id = payload.get("model_id")
    if model_id is not None and (not isinstance(model_id, str) or not 0 < len(model_id) <= 200):
        return error("Geçersiz model adı.")
    if mode is not None and (not isinstance(mode, str) or mode not in claude_setup.PERMISSION_MODES):
        return error("Geçerli bir izin modu seçin.")
    if remember is not None and not isinstance(remember, bool):
        return error("Geçersiz hatırlama değeri.")
    agent = payload.get("agent")
    if agent is not None and agent not in agents.AGENTS:
        return error("Geçerli bir kod asistanı seçin.")
    changes = {
        name: value
        for name, value in (("permission_mode", mode), ("remember_permission", remember), ("model_id", model_id), ("agent", agent))
        if value is not None
    }
    saved = server.prefs.update(**changes)
    if saved is None:
        return error("Tercih kaydedilemedi.")
    return 200, {"status": "ok", "prefs": saved}


@router.post("/api/quota")
def quota(server: "EvrenUiServer", payload: dict) -> Response:
    key = keystore.read_key(server.info)
    if not key:
        return error("Kotayı sorgulamak için önce EVREN anahtarınızı doğrulayın.")
    model_id = validate.text(payload.get("model"))
    selected = server.find_model(model_id) if model_id else None
    if selected:
        try:
            panel_status.select_model(server.info, selected["id"], selected["context_length"])
        except OSError:
            pass
    result = evren_api.get_quota(key, model_id) if model_id else evren_api.get_quota(key)
    if not result.ok or not isinstance(result.data, dict):
        message = quota_error(result)
        if result.code == "terms" or (result.status == 403 and result.code in ("", "termsVersion")):
            return 200, {"status": "error", "message": message, "terms_required": True}
        return error(message)
    try:
        panel_status.record_quota(server.info, result.data, model_id)
    except OSError:
        pass
    peak = (((selected or {}).get("raw") or {}).get("pricing") or {}).get("peak")
    return 200, {"status": "ok", "quota": {name: result.data.get(name) for name in QUOTA_FIELDS},
                 "peak": peak if isinstance(peak, dict) else None}
