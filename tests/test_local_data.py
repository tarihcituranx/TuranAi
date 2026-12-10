from __future__ import annotations

import io
import json
import tarfile
from datetime import datetime, timedelta, timezone

import pyzipper
import pytest

from core import history_backup, panel_status, updates


def test_encrypted_history_preserves_sessions_and_excludes_settings(tmp_path):
    config = tmp_path / "config"
    project = config / "projects" / "fixture-project"
    project.mkdir(parents=True)
    transcript = b'{"type":"assistant"}\n'
    (project / "session.jsonl").write_bytes(transcript)
    (config / "settings.json").write_text("fixture settings", encoding="utf-8")
    archive, count = history_backup.export_history(config, tmp_path, "test archive password")
    assert count == 1 and sorted(p.name for p in tmp_path.iterdir()) == [config.name, archive.name]
    with pyzipper.AESZipFile(str(archive)) as sealed:
        assert sealed.namelist() == ["sohbetler.tar.gz"]
        assert sealed.infolist()[0].flag_bits & 1
        sealed.setpassword(b"wrong")
        with pytest.raises(RuntimeError):
            sealed.read("sohbetler.tar.gz")
        sealed.setpassword(b"test archive password")
        with tarfile.open(fileobj=io.BytesIO(sealed.read("sohbetler.tar.gz")), mode="r:gz") as inner:
            assert inner.getnames() == ["projects/fixture-project/session.jsonl"]
            assert inner.extractfile(inner.getmembers()[0]).read() == transcript


def test_local_usage_deduplicates_message_snapshots_and_counts_token_kinds(tmp_path):
    project = tmp_path / "projects" / "fixture"
    project.mkdir(parents=True)
    now = datetime(2026, 12, 10, 14, tzinfo=timezone.utc)
    seen = now - timedelta(minutes=10)

    def message(id_, when, output):
        return {"type": "assistant", "timestamp": when.isoformat(), "message": {
            "id": id_, "model": "fixture-model", "usage": {"input_tokens": 4, "output_tokens": output, "cache_read_input_tokens": 2},
        }}

    entries = [message("one", seen, 3), message("one", seen, 5), message("older", now - timedelta(hours=2), 1)]
    (project / "session.jsonl").write_text("\n".join(map(json.dumps, entries)), encoding="utf-8")
    stats = panel_status.usage_statistics(tmp_path, now)
    assert stats["hour"] == {"tokens": 11, "top_model": "fixture-model", "top_model_tokens": 11}
    assert stats["day"]["tokens"] == 18


def test_version_comparison_uses_numbers():
    assert updates._version_parts("v2.10.0") > updates._version_parts("2.9.9")
    with pytest.raises(ValueError):
        updates._version_parts("v2.4.0-beta")
