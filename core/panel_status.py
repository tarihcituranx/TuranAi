"""Sistem paneli için EVREN kota özeti ve yerel sohbet istatistikleri."""
from __future__ import annotations

import json
import os
import tempfile
import threading
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import ai_ecosystem, evren_api, keystore
from .platform_info import PlatformInfo

_CACHE_LOCK = threading.Lock()
_TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
_QUOTA_FIELDS = ("daily_remaining_tokens", "daily_limit_tokens", "daily_reset_at")


def _assistant_usage(path: Path):
    try:
        with path.open(encoding="utf-8", errors="replace") as file:
            for index, line in enumerate(file):
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict) or item.get("type") != "assistant":
                        continue
                    record = item["message"]
                    model = record["model"]
                    usage = record["usage"]
                    when = datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")).timestamp()
                    tokens = sum(value for name in _TOKEN_FIELDS if isinstance((value := usage.get(name, 0)), int) and value >= 0)
                    if isinstance(model, str) and model and tokens:
                        yield record.get("id") or (path, index), model, when, tokens
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                    continue
    except OSError:
        return


def usage_statistics(config_dir: Path, now: datetime | None = None) -> dict:
    now = now or datetime.now()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    boundaries = {
        "hour": now.timestamp() - 3600,
        "day": midnight.timestamp(),
        "week": (midnight - timedelta(days=midnight.weekday())).timestamp(),
        "month": midnight.replace(day=1).timestamp(),
        "year": midnight.replace(month=1, day=1).timestamp(),
    }
    tallies = {period: Counter() for period in boundaries}
    messages = {}
    projects = config_dir / "projects"
    if projects.is_dir() and not projects.is_symlink():
        for path in projects.rglob("*.jsonl"):
            if not path.is_file() or path.is_symlink():
                continue
            for id_, model, when, tokens in _assistant_usage(path):
                if boundaries["year"] <= when <= now.timestamp():
                    previous = messages.get(id_)
                    if previous:
                        when, tokens = min(when, previous[1]), max(tokens, previous[2])
                    messages[id_] = model, when, tokens
    for model, when, tokens in messages.values():
        for period, start in boundaries.items():
            if when >= start:
                tallies[period][model] += tokens
    result = {}
    for period, tally in tallies.items():
        top = tally.most_common(1)
        result[period] = {
            "tokens": sum(tally.values()),
            "top_model": top[0][0] if top else None,
            "top_model_tokens": top[0][1] if top else 0,
        }
    return result


def read_status(info: PlatformInfo) -> dict:
    try:
        value = json.loads((info.config_dir / "panel-status.json").read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_status(info: PlatformInfo, status: dict) -> None:
    info.config_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=info.config_dir, delete=False) as temp:
        path = Path(temp.name)
        try:
            json.dump(status, temp, ensure_ascii=False)
        except BaseException:
            temp.close()
            path.unlink(missing_ok=True)
            raise
    try:
        path.replace(info.config_dir / "panel-status.json")
    finally:
        path.unlink(missing_ok=True)


def select_model(info: PlatformInfo, model: str, context_length: int | None) -> None:
    with _CACHE_LOCK:
        status = read_status(info)
        if status.get("model") != model or status.get("context_length") != context_length:
            _save_status(info, {**status, "model": model, "context_length": context_length})


def record_quota(info: PlatformInfo, quota: dict, model: str | None = None) -> dict:
    with _CACHE_LOCK:
        status = read_status(info)
        if model is not None and status.get("model") != model:
            return status
        status.update({field: quota.get(field) for field in _QUOTA_FIELDS})
        status["checked_at"] = datetime.now().astimezone().isoformat()
        _save_status(info, status)
        return status


def refresh(info: PlatformInfo) -> dict:
    key = keystore.read_key(info)
    status = read_status(info)
    model = status.get("model")
    if key:
        if not model:
            models = evren_api.list_models(key)
            usable = evren_api.usable_models(models.data.get("data") or []) if models.ok else []
            if usable:
                model = usable[0]["id"]
                select_model(info, model, usable[0].get("context_length"))
        quota = evren_api.get_quota(key, model)
        if quota.ok:
            status = record_quota(info, quota.data, model)
        else:
            status = {**status, "refresh_error": True}
    return {**status, "has_key": bool(key), "usage": usage_statistics(ai_ecosystem.claude_config_dir(info))}
