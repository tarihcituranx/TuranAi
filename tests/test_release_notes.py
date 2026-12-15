"""Sürüm notu üretici: başlık öneki ve Co-Authored-By satırları atılır."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("release_notes", Path(__file__).parents[1] / "scripts" / "release_notes.py")
release_notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_notes)


def test_format_notes():
    text = release_notes.format_notes([
        ("TuranX Code v2.7.1: bayraklar gösteriliyor", "- madde bir\n\nCo-Authored-By: X <x@y>"),
        ("Küçük düzeltme", ""),
    ])
    assert "### Bayraklar gösteriliyor" in text and "- madde bir" in text
    assert "Co-Authored-By" not in text and "### Küçük düzeltme" in text
    assert "otomatik derlenir" in text


def test_empty_notes():
    assert "Küçük düzeltmeler." in release_notes.format_notes([])
