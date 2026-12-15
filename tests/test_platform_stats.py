"""EVREN'in herkese açık durum ve CR kazanma kuralları uçları."""
from __future__ import annotations

import json
from unittest import mock

from core import platform_stats


SAMPLE = {
    "health": "iyi", "wait": "orta", "online_models": 14, "total_models": 15,
    "total_tokens": 1, "daily_usage": [],
    "models": [
        {"api_name": "deepseek-v4.1-flash", "is_online": True, "load": "yogun", "speed_tps": 12.4,
         "pricing": {"input": 1}, "hf_repo": "x"},
        {"api_name": "gemma-4-31b", "is_online": True, "load": "hafif", "speed_tps": 27},
        {"api_name": "kapali-model", "is_online": False, "load": "<script>", "speed_tps": -3},
        {"api_name": 5},
        "çöp",
    ],
}


def test_parse_keeps_only_display_fields():
    out = platform_stats.parse(SAMPLE)
    assert out["health_label"] == "İyi" and out["wait_label"] == "Orta"
    assert (out["online_models"], out["total_models"]) == (14, 15)
    assert out["models"]["deepseek-v4.1-flash"] == {"online": True, "load": "yogun", "load_label": "Yoğun", "speed_tps": 12}
    assert out["models"]["gemma-4-31b"]["load_label"] == "Sakin"
    # Tanınmayan, düz kelime olmayan değerler ve geçersiz sayılar arayüze geçmez.
    assert out["models"]["kapali-model"] == {"online": False, "load": None, "load_label": None, "speed_tps": None}
    assert set(out["models"]) == {"deepseek-v4.1-flash", "gemma-4-31b", "kapali-model"}
    assert "pricing" not in json.dumps(out) and "total_tokens" not in out


def test_parse_rejects_unknown_shapes():
    assert platform_stats.parse([]) is None
    assert platform_stats.parse({"models": "yok"}) is None
    assert platform_stats.parse({"models": []})["models"] == {}


def test_live_status_is_cached_and_failures_back_off():
    platform_stats.reset_cache()
    with mock.patch.object(platform_stats, "_fetch", return_value={"models": {}}) as fetch:
        assert platform_stats.live_status(now=1000) == {"models": {}}
        platform_stats.live_status(now=1050)
        assert fetch.call_count == 1
        platform_stats.live_status(now=1000 + platform_stats._TTL + 1)
        assert fetch.call_count == 2
    platform_stats.reset_cache()
    with mock.patch.object(platform_stats, "_fetch", return_value=None) as fetch:
        assert platform_stats.live_status(now=5000) is None
        assert platform_stats.live_status(now=5030) is None
        assert fetch.call_count == 1
    platform_stats.reset_cache()


def test_earning_rules_are_sorted_and_cleaned():
    rules = platform_stats.parse_earning_rules([
        {"slug": "a", "name": "Etiket Onaylama", "description": None, "cr_reward": 0.1, "max_daily": 100, "category": "ANNOTATION"},
        {"slug": "b", "name": "Günlük Giriş", "description": None, "cr_reward": 10.0, "max_daily": 1, "category": "SOCIAL"},
        {"slug": "c", "name": "  ", "cr_reward": 5},
        {"slug": "d", "name": "Bozuk", "cr_reward": "çok"},
        {"slug": "e", "name": "Yeni", "cr_reward": 3, "max_daily": True, "category": "NEW_THING"},
    ])
    assert [rule["name"] for rule in rules] == ["Günlük Giriş", "Yeni", "Etiket Onaylama"]
    assert rules[0] == {"name": "Günlük Giriş", "description": None, "cr_reward": 10.0, "max_daily": 1, "category": "Topluluk"}
    assert rules[1]["max_daily"] is None and rules[1]["category"] == "New_thing"
    assert platform_stats.parse_earning_rules({"rules": []}) is None


def test_requests_never_carry_the_api_key():
    platform_stats.reset_cache()
    seen = []

    class _Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n=-1): return json.dumps(SAMPLE).encode()

    def fake_open(req, timeout):
        seen.append({k.lower(): v for k, v in req.header_items()})
        return _Resp()

    with mock.patch.object(platform_stats._OPENER, "open", side_effect=fake_open):
        assert platform_stats.live_status(now=1)["health"] == "iyi"
    assert seen and all("x-api-key" not in h and "authorization" not in h for h in seen)
    platform_stats.reset_cache()
