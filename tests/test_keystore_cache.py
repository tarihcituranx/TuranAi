"""Anahtar belleği: tekrar okumada kasaya gidilmez, kaydetme ve silme belleği boşaltır."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from core import keystore


def _info(tmp_path: Path):
    return SimpleNamespace(key="linux", config_dir=tmp_path)


def test_found_key_is_reused(tmp_path):
    info = _info(tmp_path)
    with mock.patch.object(keystore, "_read_key_from_store", return_value="evren_llm_abc") as store:
        assert keystore.read_key(info) == "evren_llm_abc"
        assert keystore.read_key(info) == "evren_llm_abc"
    assert store.call_count == 1
    keystore._forget(info)


def test_missing_key_is_not_remembered(tmp_path):
    info = _info(tmp_path)
    with mock.patch.object(keystore, "_read_key_from_store", side_effect=[None, "evren_llm_new"]):
        assert keystore.read_key(info) is None
        assert keystore.read_key(info) == "evren_llm_new"
    keystore._forget(info)


def test_delete_forgets_cached_key(tmp_path):
    info = _info(tmp_path)
    with mock.patch.object(keystore, "_read_key_from_store", return_value="evren_llm_old"):
        keystore.read_key(info)
    with mock.patch("keyring.delete_password", side_effect=Exception), \
         mock.patch.object(keystore, "_read_key_from_store", return_value=None):
        keystore.delete_key(info)
        assert keystore.read_key(info) is None
