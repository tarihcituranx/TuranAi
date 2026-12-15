"""İsteğe bağlı hata kaydı: kapalıyken yazmaz, kişisel bilgileri temizler."""
from pathlib import Path

from core import error_log


def test_disabled_by_default_writes_nothing(tmp_path):
    error_log.configure(tmp_path, False, "9.9.9")
    error_log.record("sunucu", "patladı")
    assert not (tmp_path / error_log.FILE_NAME).exists()
    assert error_log.entries() == []


def test_scrubs_personal_data(tmp_path):
    error_log.configure(tmp_path, True, "9.9.9")
    home = str(Path.home())
    error_log.record("sunucu", f"{home}/Belgeler/x.py açılamadı; api_key=abc123SECRETxyz e-posta ali@example.com IP 88.230.12.34",
                     detail="X-API-Key: fake1234567890abcdefghijklmnop12")
    item = error_log.entries()[-1]
    text = item["message"] + item["detail"]
    assert home not in text and "~/Belgeler/x.py" in text
    assert "abc123SECRETxyz" not in text and "ali@example.com" not in text
    assert "88.230.x.x" in text and "fake1234567890abcdefghijklmnop12" not in text
    assert item["version"] == "9.9.9"


def test_keeps_last_entries_and_clears(tmp_path):
    error_log.configure(tmp_path, True)
    for index in range(error_log.MAX_ENTRIES + 5):
        error_log.record("sunucu", f"hata {index}")
    items = error_log.entries()
    assert len(items) == error_log.MAX_ENTRIES and items[-1]["message"] == f"hata {error_log.MAX_ENTRIES + 4}"
    assert "hata" in error_log.report() and "issues/new?" in error_log.issue_url("o/r")
    error_log.clear()
    assert error_log.entries() == []
    error_log.configure(tmp_path, False)


def test_exception_traceback_recorded(tmp_path):
    error_log.configure(tmp_path, True)
    try:
        raise ValueError("bozuk veri")
    except ValueError as exc:
        error_log.record("sunucu", str(exc), exc, "POST /api/x")
    item = error_log.entries()[-1]
    assert "ValueError" in item["detail"] and item["where"] == "POST /api/x"
    error_log.configure(tmp_path, False)
