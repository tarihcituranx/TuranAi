"""EVREN model listesini arayüzün gösterebileceği biçime çevirir."""
from __future__ import annotations

import re
from decimal import Decimal

from .. import evren_api


def parameter_size(model: dict, prefix: str = "") -> int | None:
    """Model adındaki `70b`, `a3b` gibi parametre sayılarını okur."""
    pattern = rf"(?:^|[-_/]){prefix}(\d{{1,5}}(?:\.\d{{1,4}})?)b(?=$|[-_/])"
    for label in (model.get("source_model") or "", model["id"]):
        match = re.search(pattern, label, re.IGNORECASE)
        if match:
            return int(Decimal(match[1]) * 1_000_000_000)
    return None


def serialize_models(raw_models: list[dict]) -> list[dict]:
    out = []
    for m in evren_api.usable_models(raw_models):
        declared = m.get("parameter_count")
        parameters = declared or parameter_size(m)
        pricing = m.get("pricing") or {}
        out.append({
            "id": m["id"],
            "raw": m,
            "context_length": m.get("context_length"),
            "default_max_output_tokens": m.get("default_max_output_tokens"),
            "parameter_count": parameters,
            "parameters_from_name": bool(parameters and not declared),
            "active_parameters_from_name": parameter_size(m, "a"),
            "capabilities": m.get("capabilities") or {},
            "modalities": m.get("modalities") or [],
            "pricing": pricing,
            "metadata": {key: m.get(key) for key in ("source_model", "precision", "architecture", "owned_by", "license")},
            "peak_active": evren_api.peak_active(m),
            "peak_multiplier": (pricing.get("peak") or {}).get("multiplier"),
        })
    return out


def public(models: list[dict]) -> list[dict]:
    """Arayüze ham API verisi (`raw`) gönderilmez."""
    return [{k: v for k, v in m.items() if k != "raw"} for m in models]
