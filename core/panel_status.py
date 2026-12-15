"""Sistem paneli için EVREN kota özeti ve yerel sohbet istatistikleri."""
from __future__ import annotations

import json
import tempfile
import threading
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import ai_ecosystem, evren_api, keystore
from .platform_info import PlatformInfo

_CACHE_LOCK = threading.Lock()
_TOKEN_FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
_QUOTA_FIELDS = ("daily_remaining_tokens", "daily_limit_tokens", "daily_reset_at", "remaining_cr")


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
                    parts = {name: value if isinstance((value := usage.get(name, 0)), int) and value >= 0 else 0 for name in _TOKEN_FIELDS}
                    if isinstance(model, str) and model and sum(parts.values()):
                        yield record.get("id") or (path, index), model, when, parts
                except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
                    continue
    except OSError:
        return


def evren_model_ids(info: PlatformInfo) -> set[str]:
    """EVREN kataloğundaki model adları (TuranX Code'un model önbelleğinden)."""
    try:
        data = json.loads((info.config_dir / "models-cache.json").read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else data.get("data") or []
        return {item["id"] for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)}
    except (OSError, ValueError, AttributeError):
        return set()


def _is_evren(model: str, catalog: set[str]) -> bool:
    if catalog:
        return model in catalog
    # Katalog yoksa: Anthropic modellerini ve Claude Code'un iç kayıtlarını say.
    return not model.lower().startswith(("claude", "<"))


def usage_statistics(config_dir: Path, now: datetime | None = None, catalog: set[str] | None = None) -> dict:
    """Claude Code kayıtlarından yalnız EVREN modelleriyle yapılan kullanım.

    tokens: hepsi; sent: yeni gönderilen (girdi + önbelleğe yazılan); cached: önbellekten
    okunan; output: modelin yazdığı; replies: yanıt sayısı.
    """
    now = now or datetime.now()
    catalog = catalog or set()
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    boundaries = {
        "hour": now.timestamp() - 3600,
        "day": midnight.timestamp(),
        "week": (midnight - timedelta(days=midnight.weekday())).timestamp(),
        "month": midnight.replace(day=1).timestamp(),
        "year": midnight.replace(month=1, day=1).timestamp(),
    }
    tallies = {period: Counter() for period in boundaries}
    kinds = {period: Counter() for period in boundaries}
    messages = {}
    projects = config_dir / "projects"
    if projects.is_dir() and not projects.is_symlink():
        for path in projects.rglob("*.jsonl"):
            if not path.is_file() or path.is_symlink():
                continue
            for id_, model, when, parts in _assistant_usage(path):
                if boundaries["year"] <= when <= now.timestamp() and _is_evren(model, catalog):
                    previous = messages.get(id_)
                    if previous:
                        when = min(when, previous[1])
                        parts = {k: max(parts[k], previous[2][k]) for k in parts}
                    messages[id_] = model, when, parts, path
    replies_by_model = {period: Counter() for period in boundaries}
    for model, when, parts, _path in messages.values():
        for period, start in boundaries.items():
            if when >= start:
                tallies[period][model] += sum(parts.values())
                kinds[period]["sent"] += parts["input_tokens"] + parts["cache_creation_input_tokens"]
                kinds[period]["cached"] += parts["cache_read_input_tokens"]
                kinds[period]["output"] += parts["output_tokens"]
                kinds[period]["replies"] += 1
                replies_by_model[period][model] += 1
    result = {}
    for period, tally in tallies.items():
        top = tally.most_common(1)
        result[period] = {
            "tokens": sum(tally.values()),
            "top_model": top[0][0] if top else None,
            "top_model_tokens": top[0][1] if top else 0,
            **{key: kinds[period][key] for key in ("sent", "cached", "output", "replies")},
            "models": [{"model": m, "tokens": t, "replies": replies_by_model[period][m]} for m, t in tally.most_common(5)],
        }
    result["highlights"] = _highlights([(when, path) for _m, when, _p, path in messages.values()], now)
    return result


def _highlights(events: list, now: datetime) -> dict:
    """Bu yılın özeti: kaç gün kullanıldı, en uzun seri, en yoğun gün ve saat, proje ve oturum sayısı."""
    if not events:
        return {"active_days": 0}
    days = Counter(datetime.fromtimestamp(when).date() for when, _ in events)
    hours = Counter(datetime.fromtimestamp(when).hour for when, _ in events)
    ordered = sorted(days)
    longest = run = 1
    for before, after in zip(ordered, ordered[1:]):
        run = run + 1 if (after - before).days == 1 else 1
        longest = max(longest, run)
    busiest, busiest_count = days.most_common(1)[0]
    return {
        "active_days": len(days),
        "longest_streak": longest,
        "busiest_day": busiest.isoformat(),
        "busiest_day_replies": busiest_count,
        "favorite_hour": hours.most_common(1)[0][0],
        "projects": len({path.parent.name for _, path in events}),
        "sessions": len({path for _, path in events}),
        "first_day": ordered[0].isoformat(),
    }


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


def _model_peak(info: PlatformInfo, model: str | None) -> dict | None:
    """Seçili modelin yoğun saat tarifesi (günler, başlangıç/bitiş, çarpan), model önbelleğinden."""
    try:
        data = json.loads((info.config_dir / "models-cache.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for item in data if isinstance(data, list) else []:
        if isinstance(item, dict) and item.get("id") == model:
            peak = (item.get("pricing") or {}).get("peak")
            if isinstance(peak, dict) and peak.get("start") and peak.get("end"):
                return {key: peak.get(key) for key in ("multiplier", "days", "start", "end", "timezone", "excluded_dates")}
            return {}
    return None


def record_quota(info: PlatformInfo, quota: dict, model: str | None = None) -> dict:
    with _CACHE_LOCK:
        status = read_status(info)
        if model is not None and status.get("model") != model:
            return status
        status.update({field: quota.get(field) for field in _QUOTA_FIELDS})
        # EVREN CR bakiyesini metin olarak gönderir ("1007.0225").
        try:
            status["remaining_cr"] = float(status["remaining_cr"]) if status.get("remaining_cr") is not None else None
        except (TypeError, ValueError):
            status["remaining_cr"] = None
        peak = _model_peak(info, status.get("model"))
        if peak is not None:
            status["peak"] = peak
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
    return {**status, "has_key": bool(key), "usage": usage_statistics(ai_ecosystem.claude_config_dir(info), catalog=evren_model_ids(info))}
