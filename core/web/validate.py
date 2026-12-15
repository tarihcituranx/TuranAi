"""Arayüzden gelen değerlerin denetimi. Geçersiz değer `None` olarak döner."""
from __future__ import annotations

from pathlib import Path
from typing import Any

MAX_PATH = 4096
MAX_ID = 200
MAX_PASSWORD = 512


def text(value: Any, limit: int = MAX_ID) -> str | None:
    if not isinstance(value, str) or not value or len(value) > limit or "\x00" in value:
        return None
    return value


def password(value: Any) -> str | None:
    return text(value, MAX_PASSWORD)


def positive_int(value: Any, default: int = 1) -> int:
    if isinstance(value, bool):
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default


def string_list(value: Any, limit: int = 50) -> list[str] | None:
    if not isinstance(value, list) or len(value) > limit:
        return None
    if not all(text(item) for item in value):
        return None
    return list(value)


def workdir(value: Any, fallback: Path) -> Path | None:
    """Mutlak ve kullanılabilir bir çalışma klasörü. Henüz yoksa üst klasörü var olmalıdır."""
    if value in (None, ""):
        return fallback
    raw = text(value.strip() if isinstance(value, str) else value, MAX_PATH)
    if raw is None:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        return None
    if path.exists():
        return path if path.is_dir() else None
    return path if path.parent.is_dir() else None
