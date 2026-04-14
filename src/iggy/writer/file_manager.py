"""Manage hand history output files for PokerTracker 4 import."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from iggy.hand.hand_model import HandModel
from iggy.writer.pokerstars_format import format_hand

logger = logging.getLogger(__name__)


class FileManager:
    """Writes completed hands to the output directory.

    Files are organised by date: one file per day per table, named
    ``HH_<date>_<table_name>.txt``.  PokerTracker 4 can be pointed at the
    output directory to auto-import new hands.
    """

    def __init__(self, output_dir: Path):
        self._output_dir = output_dir
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._hands_written = 0

    @property
    def output_dir(self) -> Path:
        return self._output_dir

    @property
    def hands_written(self) -> int:
        return self._hands_written

    def write_hand(self, hand: HandModel) -> Path:
        """Serialize and append a hand to the appropriate output file."""
        text = format_hand(hand)

        dt = datetime.fromtimestamp(hand.timestamp, tz=timezone.utc)
        date_str = dt.strftime("%Y%m%d")
        safe_table = _sanitize_filename(hand.table_name)

        filename = f"HH_{date_str}_{safe_table}.txt"
        filepath = self._output_dir / filename

        with open(filepath, "a", encoding="utf-8") as f:
            f.write(text)

        self._hands_written += 1
        logger.info("Wrote hand #%d to %s (total: %d)", hand.hand_id, filepath, self._hands_written)
        return filepath


def _sanitize_filename(name: str) -> str:
    """Remove characters that are unsafe in filenames."""
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    return safe or "table"
