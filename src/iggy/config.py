from __future__ import annotations

import logging
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_LOCATIONS = [
    Path("config.toml"),
    Path.home() / ".config" / "iggy" / "config.toml",
]


@dataclass
class PathsConfig:
    output_dir: Path = field(default_factory=lambda: Path.home() / "poker" / "hand_histories")


@dataclass
class CaptureConfig:
    poll_interval_ms: int = 400
    table_size: str = "6max"


@dataclass
class PlayerConfig:
    hero_name: str = "Hero"


@dataclass
class DebugConfig:
    save_screenshots: bool = False
    log_level: str = "INFO"


@dataclass
class Config:
    paths: PathsConfig = field(default_factory=PathsConfig)
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    player: PlayerConfig = field(default_factory=PlayerConfig)
    debug: DebugConfig = field(default_factory=DebugConfig)

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        if path and path.exists():
            return cls._from_file(path)

        for candidate in DEFAULT_CONFIG_LOCATIONS:
            if candidate.exists():
                logger.info("Loading config from %s", candidate)
                return cls._from_file(candidate)

        logger.info("No config file found, using defaults")
        return cls()

    @classmethod
    def _from_file(cls, path: Path) -> Config:
        with open(path, "rb") as f:
            raw = tomllib.load(f)

        cfg = cls()

        if "paths" in raw:
            p = raw["paths"]
            if "output_dir" in p:
                cfg.paths.output_dir = Path(p["output_dir"]).expanduser()

        if "capture" in raw:
            c = raw["capture"]
            if "poll_interval_ms" in c:
                cfg.capture.poll_interval_ms = int(c["poll_interval_ms"])
            if "table_size" in c:
                cfg.capture.table_size = str(c["table_size"])

        if "player" in raw:
            pl = raw["player"]
            if "hero_name" in pl:
                cfg.player.hero_name = str(pl["hero_name"])

        if "debug" in raw:
            d = raw["debug"]
            if "save_screenshots" in d:
                cfg.debug.save_screenshots = bool(d["save_screenshots"])
            if "log_level" in d:
                cfg.debug.log_level = str(d["log_level"])

        return cfg
