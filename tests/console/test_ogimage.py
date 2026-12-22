"""OG share-image rotation: deterministic pick, env sources, local fallback."""

import time
from pathlib import Path

import pytest

from console import config, ogimage


def test_pick_advances_each_interval_and_wraps():
    assert [ogimage.pick(t, 3600.0, 3) for t in (0.0, 3600.0, 7200.0, 10800.0)] == [0, 1, 2, 0]


def test_pick_is_deterministic_within_interval():
    assert ogimage.pick(100.0, 3600.0, 3) == ogimage.pick(3599.9, 3600.0, 3)


def test_pick_single_source():
    assert ogimage.pick(0.0, 3600.0, 1) == 0
    assert ogimage.pick(99999.0, 3600.0, 1) == 0


def test_invalid_interval_raises(monkeypatch):
    # float("abc") -> ValueError; the rest are rejected by the module's own
    # guard (inf/nan would otherwise pin one image forever, silently).
    for bad in ("abc", "0", "-24", "inf", "nan", "1e309"):
        monkeypatch.setenv("OG_ROTATE_HOURS", bad)
        with pytest.raises(ValueError):
            ogimage.active_source(now=0.0)


def test_invalid_interval_raises_even_without_sources(monkeypatch, tmp_path):
    # A broken OG_ROTATE_HOURS must stay loud even when no sources resolve:
    # a 404 must never hide the misconfiguration.
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    monkeypatch.setattr(config, "OG_IMAGES_DIR", tmp_path / "empty")
    monkeypatch.setenv("OG_ROTATE_HOURS", "0")
    with pytest.raises(ValueError):
        ogimage.active_source(now=0.0)


def test_sources_env_urls_in_order(monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS", "https://a.example/1.png, https://b.example/2.png ,")
    assert ogimage.active_source(now=0.0) == "https://a.example/1.png"


def test_sources_blank_env_falls_back(monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS", " , ,")
    src = ogimage.active_source(now=0.0)
    assert isinstance(src, Path) and src.suffix == ".png"


def test_sources_env_unset_uses_committed_fallback(monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    sources = ogimage._sources()
    assert len(sources) >= 3 and all(isinstance(s, Path) for s in sources)


def test_local_mode_picks_from_committed_dir(monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    expected = sorted(config.OG_IMAGES_DIR.glob("*.png"))[
        ogimage.pick(time.time(), 24 * 3600.0, 3)]
    assert ogimage.active_source() == expected
