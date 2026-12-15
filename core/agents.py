"""TuranX Code'un açabildiği kod asistanları: Claude Code, OpenAI Codex CLI ve OpenCode.

Codex ve OpenCode, EVREN'e gerçekten bağlanıp dosya oluşturma, komut çalıştırma ve dosya düzenleme
görevini yaparak doğrulandı (deepseek-v4.1-flash, qwen3.8-flash-next, glm-5.3). Aider aynı testte
komut çalıştıramadığı için listede yoktur.

İkisi de kullanıcının kendi ayarlarına dokunulmadan açılır:
- Codex: EVREN sağlayıcısı yalnız komut satırındaki `-c` değerleriyle tanımlanır (`~/.codex` değişmez),
  istekler EVREN'in Responses API'sine (`/v1/responses`) gider.
- OpenCode: oturuma özel bir ayar dosyası `OPENCODE_CONFIG` ile verilir, OpenAI uyumlu
  `/v1/chat/completions` kullanılır; `--standalone` ile arka planda servis bırakmaz.
Anahtar ayar dosyalarına yazılmaz: oturum açılırken güvenli kasadan okunup yalnız o terminalin
ortamına `EVREN_API_KEY` olarak konur.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from . import ai_ecosystem, evren_api
from .platform_info import PlatformInfo

KEY_ENV = "EVREN_API_KEY"
DEFAULT = "claude"


@dataclass(frozen=True)
class Agent:
    id: str
    label: str
    maker: str
    install_link: str | None   # system.EXTERNAL_LINKS anahtarı
    exit_hint: str


AGENTS: dict[str, Agent] = {
    "claude": Agent("claude", "Claude Code", "Anthropic", None, "/exit yazın"),
    "codex": Agent("codex", "Codex CLI", "OpenAI", "install-codex", "/quit yazın ya da Ctrl+C’ye iki kez basın"),
    "opencode": Agent("opencode", "OpenCode", "açık kaynak", "install-opencode", "/exit yazın ya da Ctrl+C’ye basın"),
}


def binaries(info: PlatformInfo) -> dict[str, Path | None]:
    found = {cli.id: cli.path for cli in ai_ecosystem.detect_ai_clis(info)}
    return {agent_id: found.get(agent_id) for agent_id in AGENTS}


def public_list(info: PlatformInfo) -> list[dict]:
    """Arayüz için: her asistanın adı, yapımcısı ve kurulu olup olmadığı (yol gösterilmez)."""
    paths = binaries(info)
    return [
        {"id": a.id, "label": a.label, "maker": a.maker, "installed": paths[a.id] is not None,
         "install_link": a.install_link}
        for a in AGENTS.values()
    ]


# ---------- Codex CLI ----------

def _toml(value: str) -> str:
    return json.dumps(value)  # JSON dizesi geçerli bir TOML temel dizesidir.


CODEX_PERMISSIONS = {
    "plan": ["-s", "read-only", "-a", "on-request"],
    "manual": ["-s", "workspace-write", "-a", "on-request"],
    "bypassPermissions": ["--dangerously-bypass-approvals-and-sandbox"],
}


def codex_argv(binary: Path, model: dict, permission_mode: str) -> list[str]:
    argv = [
        str(binary),
        "-c", "model_provider=evren",
        "-c", f"model_providers.evren.name={_toml('EVREN')}",
        "-c", f"model_providers.evren.base_url={_toml(evren_api.BASE)}",
        "-c", f"model_providers.evren.env_key={_toml(KEY_ENV)}",
        "-c", f"model_providers.evren.wire_api={_toml('responses')}",
        "-m", model["id"],
    ]
    context = model.get("context_length")
    if isinstance(context, int) and context > 0:
        argv += ["-c", f"model_context_window={context}"]
    return argv + CODEX_PERMISSIONS[permission_mode]


# ---------- OpenCode ----------

OPENCODE_PERMISSIONS = {
    "plan": {"edit": "deny", "bash": "ask"},
    "manual": {"edit": "ask", "bash": "ask"},
    "bypassPermissions": {"edit": "allow", "bash": "allow"},
}


def opencode_config(models: list[dict], model_id: str, permission_mode: str) -> dict:
    entries = {}
    for model in models:
        if model["id"] != model_id and not (model.get("capabilities") or {}).get("tools"):
            continue  # Kod asistanı araç çağırabilen model ister.
        entry: dict = {"name": model["id"], "tool_call": True}
        limit = {}
        if isinstance(model.get("context_length"), int):
            limit["context"] = model["context_length"]
        if isinstance(model.get("default_max_output_tokens"), int):
            limit["output"] = model["default_max_output_tokens"]
        if limit:
            entry["limit"] = limit
        entries[model["id"]] = entry
    config = {
        "$schema": "https://opencode.ai/config.json",
        "provider": {
            "evren": {
                "npm": "@ai-sdk/openai-compatible",
                "name": "EVREN",
                "options": {"baseURL": evren_api.BASE, "apiKey": "{env:" + KEY_ENV + "}"},
                "models": entries,
            }
        },
        "model": f"evren/{model_id}",
        "permission": OPENCODE_PERMISSIONS[permission_mode],
        "autoupdate": False,
        "share": "disabled",
    }
    if permission_mode == "plan":
        config["default_agent"] = "plan"
    return config


def write_opencode_config(info: PlatformInfo, models: list[dict], model_id: str, permission_mode: str) -> Path:
    """Oturuma özel OpenCode ayarı; anahtar içermez (yalnız `{env:EVREN_API_KEY}` başvurusu)."""
    info.config_dir.mkdir(parents=True, exist_ok=True)
    path = info.config_dir / "opencode-evren.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(opencode_config(models, model_id, permission_mode), ensure_ascii=False, indent=2),
                    encoding="utf-8")
    os.replace(temp, path)
    return path


def opencode_argv(binary: Path) -> list[str]:
    return [str(binary), "--standalone"]
