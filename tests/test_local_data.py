from __future__ import annotations

import hashlib
import io
import json
import tarfile
import threading
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pyzipper
import pytest

from core import history_backup, panel_status, updates
from core import platform_info as pi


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
        # AES-ZIP'in 2 baytlık parola denetimi yanlış parolayı 65536'da bir kaçırır;
        # o zaman hata bir sonraki HMAC denetiminde BadZipFile olarak gelir.
        with pytest.raises((RuntimeError, pyzipper.BadZipFile)):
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
    assert stats["hour"] == {"tokens": 11, "top_model": "fixture-model", "top_model_tokens": 11,
                             "sent": 4, "cached": 2, "output": 5, "replies": 1,
                             "models": [{"model": "fixture-model", "tokens": 11, "replies": 1}]}
    assert stats["highlights"]["active_days"] == 1 and stats["highlights"]["sessions"] == 1
    assert stats["day"]["tokens"] == 18 and stats["day"]["replies"] == 2


def test_local_usage_counts_only_evren_models(tmp_path):
    project = tmp_path / "projects" / "fixture"
    project.mkdir(parents=True)
    now = datetime(2026, 12, 10, 14, tzinfo=timezone.utc)

    def message(id_, model):
        return {"type": "assistant", "timestamp": (now - timedelta(minutes=5)).isoformat(),
                "message": {"id": id_, "model": model, "usage": {"input_tokens": 10, "output_tokens": 5}}}

    entries = [message("a", "deepseek-v4.1-flash"), message("b", "claude-opus-5-5"), message("c", "<synthetic>"), message("d", "glm-5.3")]
    (project / "session.jsonl").write_text("\n".join(map(json.dumps, entries)), encoding="utf-8")
    assert panel_status.usage_statistics(tmp_path, now)["day"]["replies"] == 2
    only = panel_status.usage_statistics(tmp_path, now, catalog={"deepseek-v4.1-flash"})["day"]
    assert only["replies"] == 1 and only["tokens"] == 15 and only["top_model"] == "deepseek-v4.1-flash"


def test_version_comparison_uses_numbers():
    assert updates._version_parts("v2.10.0") > updates._version_parts("2.9.9")
    with pytest.raises(ValueError):
        updates._version_parts("v2.4.0-beta")


def test_updater_installs_once_and_rejects_corrupted_download(tmp_path, monkeypatch):
    info = replace(pi.detect(), install_dir=tmp_path)
    monkeypatch.setattr(updates, "_asset_name", lambda _: updates._SOURCE_ASSET)
    monkeypatch.setattr(updates, "installed_version", lambda: "2.3.3")
    releases = []

    def latest_release(asset, current):
        assert asset == updates._SOURCE_ASSET
        return next((release for release in releases if updates._version_parts(release.version)
                     > updates._version_parts(current)), None)

    monkeypatch.setattr(updates, "latest_release", latest_release)
    monkeypatch.setattr(updates.subprocess, "run", lambda *args, **kwargs: None)
    downloads = []

    def offer(version, *, corrupt=False):
        package = io.BytesIO()
        with zipfile.ZipFile(package, "w") as archive:
            archive.writestr("evren-code/VERSION", version)
            archive.writestr("evren-code/main.py", "print('fixture')")
            archive.writestr("evren-code/requirements.txt", updates.resource_path("requirements.txt").read_bytes())
        body = package.getvalue()
        release = updates.Release(
            version, f"https://github.com/fixture/{version}", updates._SOURCE_ASSET,
            "0" * 64 if corrupt else hashlib.sha256(body).hexdigest(), len(body),
        )
        releases.insert(0, release)

        class Opener:
            def open(self, url, **kwargs):
                downloads.append(url)
                return io.BytesIO(body)

        monkeypatch.setattr(updates.urllib.request, "build_opener", lambda *args: Opener())

    notices = []
    updater = updates.AutomaticUpdater(info, notices.append)
    offer("2.3.4")
    updater.check_once()
    versions = updates._versions_dir(info, updates._SOURCE_ASSET)
    latest = versions / "2.3.4"
    assert (latest / "VERSION").read_text() == "2.3.4"
    assert not list(versions.glob(".stage-*"))
    updater.check_once()
    assert updater.status == {"status": "ready", "version": "2.3.4"}
    assert len(downloads) == 1
    assert len(notices) == 2
    assert "başladı" in notices[0] and "kuruldu" in notices[1]

    offer("2.3.5", corrupt=True)
    assert updater.check_once(force=True) == updates._RETRY_INTERVAL
    assert len(notices) == 3
    assert "başladı" in notices[-1]
    assert updater.status == {"status": "ready", "version": "2.3.4"}
    assert latest.is_dir()
    assert not (versions / "2.3.5").exists()
    assert not list(versions.glob(".stage-*"))


def test_source_update_rejects_paths_outside_package(tmp_path):
    package = tmp_path / "source.zip"
    stage = tmp_path / "stage"
    stage.mkdir()
    with zipfile.ZipFile(package, "w") as archive:
        archive.writestr("evren-code/../outside.txt", "fixture")
    with pytest.raises(ValueError, match="geçersiz dosya yolu"):
        updates._unpack_source(package, stage)
    assert not (tmp_path / "outside.txt").exists()


def test_update_cleanup_keeps_newest_and_any_running_version(tmp_path):
    info = replace(pi.detect(), install_dir=tmp_path)
    asset = updates._SOURCE_ASSET
    versions = updates._versions_dir(info, asset)
    for version in ("2.3.3", "2.3.4", "2.3.5"):
        directory = versions / version
        directory.mkdir(parents=True)
        (directory / "main.py").touch()
    with updates._lease(versions, "2.3.3", info):
        updates._prune_versions(versions, asset, info)
        assert (versions / "2.3.3").is_dir()
        assert not (versions / "2.3.4").exists()
    updates._prune_versions(versions, asset, info)
    assert not (versions / "2.3.3").exists()
    assert (versions / "2.3.5").is_dir()


def test_updater_checks_in_background_without_a_user_action(tmp_path, monkeypatch):
    info = replace(pi.detect(), install_dir=tmp_path)
    monkeypatch.setattr(updates, "_asset_name", lambda _: updates._SOURCE_ASSET)
    updater = updates.AutomaticUpdater(info)
    checked = threading.Event()
    monkeypatch.setattr(updater, "_check", lambda versions: checked.set())
    updater.start()
    try:
        assert checked.wait(3)
    finally:
        updater.stop()
