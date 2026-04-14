"""Tests for configuration loading."""

import tempfile
from pathlib import Path

from iggy.config import Config


def test_default_config():
    cfg = Config()
    assert cfg.capture.poll_interval_ms == 400
    assert cfg.capture.table_size == "6max"
    assert cfg.player.hero_name == "Hero"
    assert cfg.debug.save_screenshots is False


def test_load_from_file():
    toml_content = b"""
[paths]
output_dir = "/tmp/test_hands"

[capture]
poll_interval_ms = 200
table_size = "9max"

[player]
hero_name = "TestHero"

[debug]
save_screenshots = true
log_level = "DEBUG"
"""
    with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
        f.write(toml_content)
        f.flush()
        cfg = Config.load(Path(f.name))

    assert cfg.paths.output_dir == Path("/tmp/test_hands")
    assert cfg.capture.poll_interval_ms == 200
    assert cfg.capture.table_size == "9max"
    assert cfg.player.hero_name == "TestHero"
    assert cfg.debug.save_screenshots is True
    assert cfg.debug.log_level == "DEBUG"


def test_load_nonexistent_uses_defaults():
    cfg = Config.load(Path("/nonexistent/config.toml"))
    assert cfg.capture.table_size == "6max"
    assert cfg.player.hero_name == "Hero"
