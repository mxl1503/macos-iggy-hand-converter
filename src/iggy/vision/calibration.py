"""Interactive calibration wizard for mapping table regions.

Captures an Ignition table screenshot and allows the user to verify or
adjust the region-of-interest coordinates.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import cv2
import numpy as np

from iggy.capture.window import IgnitionWindowFinder
from iggy.capture.screenshot import ScreenCapture
from iggy.config import Config
from iggy.vision.table_regions import get_table_regions

logger = logging.getLogger(__name__)


def run_calibration_wizard(config: Config) -> None:
    """Run the calibration wizard: capture a table and overlay ROI regions."""
    finder = IgnitionWindowFinder()
    capture = ScreenCapture()

    print("\n=== Iggy Calibration Mode ===")
    print("Looking for Ignition table windows...")

    windows = finder.find_any_ignition_window()

    if not windows:
        print(
            "\nNo Ignition windows found. Make sure Ignition Casino is running "
            "and a table is open, then try again."
        )
        print(
            "Also verify Screen Recording permission is granted in "
            "System Preferences > Privacy & Security > Screen Recording."
        )
        sys.exit(1)

    print(f"\nFound {len(windows)} Ignition window(s):")
    for wid, info in windows.items():
        print(f"  [{wid}] {info.title or '(no title)'} -- {info.bounds}")

    win_id = next(iter(windows))
    if len(windows) > 1:
        try:
            choice = input(f"\nEnter window ID to calibrate [{win_id}]: ").strip()
            if choice:
                win_id = int(choice)
        except (ValueError, EOFError):
            pass

    image = capture.capture_window(win_id)
    if image is None:
        print("Failed to capture window. Check permissions.")
        sys.exit(1)

    layout = get_table_regions(config.capture.table_size)
    h, w = image.shape[:2]

    overlay = image.copy()

    for seat_num, seat in layout.seats.items():
        sx, sy, sw, sh = seat.stack.to_pixels(w, h)
        cv2.rectangle(overlay, (sx, sy), (sx + sw, sy + sh), (0, 255, 0), 2)
        cv2.putText(overlay, f"S{seat_num} stack", (sx, sy - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

        bx, by, bw, bh = seat.bet.to_pixels(w, h)
        cv2.rectangle(overlay, (bx, by), (bx + bw, by + bh), (255, 255, 0), 2)
        cv2.putText(overlay, f"S{seat_num} bet", (bx, by - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

        for ci, card_region in enumerate(seat.cards):
            cx, cy, cw, ch = card_region.to_pixels(w, h)
            cv2.rectangle(overlay, (cx, cy), (cx + cw, cy + ch), (0, 0, 255), 2)
            cv2.putText(overlay, f"S{seat_num}c{ci}", (cx, cy - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 0, 255), 1)

    for i, comm_region in enumerate(layout.community_cards):
        cx, cy, cw, ch = comm_region.to_pixels(w, h)
        cv2.rectangle(overlay, (cx, cy), (cx + cw, cy + ch), (255, 0, 255), 2)
        cv2.putText(overlay, f"Board{i}", (cx, cy - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 0, 255), 1)

    px, py, pw, ph = layout.pot.to_pixels(w, h)
    cv2.rectangle(overlay, (px, py), (px + pw, py + ph), (0, 165, 255), 2)
    cv2.putText(overlay, "Pot", (px, py - 4),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 1)

    out_path = Path("calibration_overlay.png")
    cv2.imwrite(str(out_path), overlay)
    print(f"\nSaved calibration overlay to: {out_path.absolute()}")
    print("Open this image and verify the coloured rectangles align with:")
    print("  GREEN  = player stack amounts")
    print("  YELLOW = player bet amounts")
    print("  RED    = player cards")
    print("  PINK   = community cards (board)")
    print("  ORANGE = pot amount")
    print("\nIf regions are misaligned, adjust the fractional coordinates in")
    print("  src/iggy/vision/table_regions.py")
    print("and re-run --calibrate.")
