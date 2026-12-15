"""EVREN'in herkese açık verileri: canlı durum (sağlık, bekleme, model yoğunluğu/hızı) ve CR kazanma kuralları.

Kaynak, EVREN sitesinin kendi kullandığı `api.ssyz.org.tr/api/v1/public/` uçlarıdır. Resmî API
belgesinde yer almadığı için biçimi haber verilmeden değişebilir: yanıt beklenen biçimde değilse
hiçbir şey gösterilmez, uygulama bu bilgi olmadan da çalışır. Anahtar gönderilmez.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

from .evren_api import _OPENER

URL = "https://api.ssyz.org.tr/api/v1/public/llm-stats"
_TTL = 90           # Başarılı yanıt bu kadar saniye yeniden kullanılır.
_FAIL_TTL = 60      # Hata sonrası bu süre yeniden denenmez.
_TIMEOUT = 8

# EVREN'in kullandığı bilinen değerlerin Türkçe karşılıkları.
LOAD_LABELS = {"bos": "Boş", "hafif": "Sakin", "orta": "Orta yoğun", "yogun": "Yoğun"}
HEALTH_LABELS = {"iyi": "İyi", "orta": "Orta", "kotu": "Sorunlu", "zayif": "Sorunlu"}
WAIT_LABELS = {"dusuk": "Kısa", "az": "Kısa", "orta": "Orta", "yuksek": "Uzun", "uzun": "Uzun"}

_lock = threading.Lock()
_cache: tuple[float, dict | None] = (0.0, None)


def _label(value, labels: dict[str, str]) -> tuple[str | None, str | None]:
    """Bilinen değer Türkçe etikete çevrilir; bilinmeyen ama kısa ve düz bir kelimeyse olduğu gibi gösterilir."""
    if not isinstance(value, str):
        return None, None
    if value in labels:
        return value, labels[value]
    if value.isalpha() and len(value) <= 20:
        return value, value.capitalize()
    return None, None


def _number(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def parse(data: dict) -> dict | None:
    """Ham yanıttan yalnız gösterilecek alanları süzer; biçim tanınmazsa None."""
    if not isinstance(data, dict) or not isinstance(data.get("models"), list):
        return None
    models = {}
    for item in data["models"]:
        if not isinstance(item, dict) or not isinstance(item.get("api_name"), str):
            continue
        load, load_label = _label(item.get("load"), LOAD_LABELS)
        speed = _number(item.get("speed_tps"))
        models[item["api_name"][:200]] = {
            "online": item.get("is_online") if isinstance(item.get("is_online"), bool) else None,
            "load": load,
            "load_label": load_label,
            "speed_tps": round(speed) if speed else None,
        }
    online, total = data.get("online_models"), data.get("total_models")
    health, health_label = _label(data.get("health"), HEALTH_LABELS)
    wait, wait_label = _label(data.get("wait"), WAIT_LABELS)
    return {
        "health": health,
        "health_label": health_label,
        "wait": wait,
        "wait_label": wait_label,
        "online_models": online if isinstance(online, int) and not isinstance(online, bool) else None,
        "total_models": total if isinstance(total, int) and not isinstance(total, bool) else None,
        "models": models,
    }


def _fetch() -> dict | None:
    req = urllib.request.Request(URL, headers={"Accept": "application/json", "User-Agent": "TuranXCode/2.0"})
    try:
        with _OPENER.open(req, timeout=_TIMEOUT) as r:
            if r.status != 200:
                return None
            return parse(json.loads(r.read(2_000_000).decode("utf-8", "replace")))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None


def live_status(*, now: float | None = None) -> dict | None:
    """Önbellekli canlı durum; alınamazsa None."""
    global _cache
    now = time.monotonic() if now is None else now
    with _lock:
        fetched_at, value = _cache
        if fetched_at and now - fetched_at < (_TTL if value else _FAIL_TTL):
            return value
        value = _fetch()
        _cache = (now, value)
        return value


def reset_cache() -> None:
    global _cache, _earning_cache
    with _lock:
        _cache = (0.0, None)
        _earning_cache = (0.0, None)


# ---------- CR kazanma kuralları ----------

EARNING_URL = "https://api.ssyz.org.tr/api/v1/public/earning-rules"
_EARNING_TTL = 60 * 60
CATEGORY_LABELS = {"SOCIAL": "Topluluk", "DATA": "Veri", "CONTRIBUTION": "Katkı", "ANNOTATION": "Etiketleme"}
_earning_cache: tuple[float, list | None] = (0.0, None)


def _text(value, limit: int) -> str | None:
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else None


def parse_earning_rules(data) -> list[dict] | None:
    """Kuralları kazanç sırasına dizer; biçim tanınmazsa None."""
    if not isinstance(data, list):
        return None
    rules = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name, reward = _text(item.get("name"), 120), _number(item.get("cr_reward"))
        if not name or reward is None:
            continue
        daily = item.get("max_daily")
        category = item.get("category")
        rules.append({
            "name": name,
            "description": _text(item.get("description"), 300),
            "cr_reward": reward,
            "max_daily": daily if isinstance(daily, int) and not isinstance(daily, bool) and daily > 0 else None,
            "category": CATEGORY_LABELS.get(category) or (_text(category, 40) or "").capitalize() or None,
        })
    rules.sort(key=lambda rule: (-rule["cr_reward"], rule["name"]))
    return rules


def earning_rules(*, now: float | None = None) -> list[dict] | None:
    global _earning_cache
    now = time.monotonic() if now is None else now
    with _lock:
        fetched_at, value = _earning_cache
        if fetched_at and now - fetched_at < (_EARNING_TTL if value else _FAIL_TTL):
            return value
        req = urllib.request.Request(EARNING_URL, headers={"Accept": "application/json", "User-Agent": "TuranXCode/2.0"})
        try:
            with _OPENER.open(req, timeout=_TIMEOUT) as r:
                value = parse_earning_rules(json.loads(r.read(1_000_000).decode("utf-8", "replace"))) if r.status == 200 else None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            value = None
        _earning_cache = (now, value)
        return value
