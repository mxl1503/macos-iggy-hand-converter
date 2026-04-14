"""Find and enumerate Ignition Casino table windows via Quartz."""

from __future__ import annotations

import logging
from typing import Any

import Quartz

logger = logging.getLogger(__name__)

IGNITION_OWNER_NAMES = {"Ignition Casino Poker", "Ignition Casino", "IgnitionCasino"}

TABLE_TITLE_HINTS = [
    "Hold'em",
    "Holdem",
    "No Limit",
    "Zone Poker",
    "NLHE",
    "Table",
]


def _looks_like_table(title: str) -> bool:
    if not title:
        return False
    lowered = title.lower()
    return any(hint.lower() in lowered for hint in TABLE_TITLE_HINTS)


class WindowInfo:
    __slots__ = ("window_id", "owner_name", "title", "bounds")

    def __init__(self, window_id: int, owner_name: str, title: str, bounds: dict[str, float]):
        self.window_id = window_id
        self.owner_name = owner_name
        self.title = title
        self.bounds = bounds

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)

    @property
    def name(self) -> str:
        return self.title or f"Table-{self.window_id}"

    def __repr__(self) -> str:
        return (
            f"WindowInfo(id={self.window_id}, owner={self.owner_name!r}, "
            f"title={self.title!r}, bounds={self.bounds})"
        )


class IgnitionWindowFinder:
    """Discovers Ignition table windows using macOS Quartz APIs."""

    def __init__(self, extra_owner_names: list[str] | None = None):
        self._owner_names = set(IGNITION_OWNER_NAMES)
        if extra_owner_names:
            self._owner_names.update(extra_owner_names)
        self._warned_no_permission = False

    def find_tables(self) -> dict[int, WindowInfo]:
        """Return a dict mapping window_id -> WindowInfo for every visible Ignition table."""
        window_list = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
            Quartz.kCGNullWindowID,
        )

        if window_list is None:
            if not self._warned_no_permission:
                logger.error(
                    "CGWindowListCopyWindowInfo returned None. "
                    "Grant Screen Recording permission in System Preferences > "
                    "Privacy & Security > Screen Recording."
                )
                self._warned_no_permission = True
            return {}

        tables: dict[int, WindowInfo] = {}

        for win in window_list:
            owner = win.get(Quartz.kCGWindowOwnerName, "")
            if owner not in self._owner_names:
                continue

            wid = int(win.get(Quartz.kCGWindowNumber, 0))
            title = win.get(Quartz.kCGWindowName, "") or ""
            bounds_raw = win.get(Quartz.kCGWindowBounds, {})
            bounds = {
                "x": float(bounds_raw.get("X", 0)),
                "y": float(bounds_raw.get("Y", 0)),
                "width": float(bounds_raw.get("Width", 0)),
                "height": float(bounds_raw.get("Height", 0)),
            }

            if bounds["width"] < 100 or bounds["height"] < 100:
                continue

            if title and not _looks_like_table(title):
                logger.debug("Skipping non-table window: %r", title)
                continue

            info = WindowInfo(wid, owner, title, bounds)
            tables[wid] = info
            logger.debug("Found table window: %s", info)

        return tables

    def find_any_ignition_window(self) -> dict[int, WindowInfo]:
        """Return all Ignition windows (not just tables). Useful for calibration."""
        window_list = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
            Quartz.kCGNullWindowID,
        )
        if window_list is None:
            return {}

        results: dict[int, WindowInfo] = {}
        for win in window_list:
            owner = win.get(Quartz.kCGWindowOwnerName, "")
            if owner not in self._owner_names:
                continue
            wid = int(win.get(Quartz.kCGWindowNumber, 0))
            title = win.get(Quartz.kCGWindowName, "") or ""
            bounds_raw = win.get(Quartz.kCGWindowBounds, {})
            bounds = {
                "x": float(bounds_raw.get("X", 0)),
                "y": float(bounds_raw.get("Y", 0)),
                "width": float(bounds_raw.get("Width", 0)),
                "height": float(bounds_raw.get("Height", 0)),
            }
            results[wid] = WindowInfo(wid, owner, title, bounds)

        return results
