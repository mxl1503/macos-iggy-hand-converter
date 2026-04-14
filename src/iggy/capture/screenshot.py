"""Capture Ignition table window contents via Quartz."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import numpy as np
import Quartz
from Quartz import CGRectNull

logger = logging.getLogger(__name__)


class ScreenCapture:
    """Captures screenshots of specific windows using macOS Quartz APIs."""

    def __init__(self, debug_dir: Path | None = None):
        self._debug_dir = debug_dir
        if debug_dir:
            debug_dir.mkdir(parents=True, exist_ok=True)

    def capture_window(self, window_id: int) -> np.ndarray | None:
        """Capture a single window and return as a numpy BGR array (OpenCV format).

        Returns None if the capture fails (window closed, permissions, etc.).
        """
        cg_image = Quartz.CGWindowListCreateImage(
            CGRectNull,
            Quartz.kCGWindowListOptionIncludingWindow,
            window_id,
            Quartz.kCGWindowImageBoundsIgnoreFraming,
        )

        if cg_image is None:
            logger.debug("Failed to capture window %d", window_id)
            return None

        return self._cgimage_to_bgr(cg_image)

    @staticmethod
    def _cgimage_to_bgr(cg_image: object) -> np.ndarray | None:
        """Convert a CGImage to a BGR numpy array, handling any native pixel format.

        Rather than guessing BGRA vs RGBA, we redraw the CGImage into a
        bitmap context with a known sRGB/RGBA byte order, then read the
        resulting pixel data.  This also normalises the colour space to sRGB
        so saved screenshots match what you see on screen.
        """
        width = Quartz.CGImageGetWidth(cg_image)
        height = Quartz.CGImageGetHeight(cg_image)
        if width == 0 or height == 0:
            return None

        color_space = Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB)
        bpr = width * 4

        ctx = Quartz.CGBitmapContextCreate(
            None, width, height, 8, bpr, color_space,
            Quartz.kCGImageAlphaPremultipliedLast | Quartz.kCGBitmapByteOrderDefault,
        )
        if ctx is None:
            return None

        Quartz.CGContextDrawImage(
            ctx, Quartz.CGRectMake(0, 0, width, height), cg_image
        )

        out_image = Quartz.CGBitmapContextCreateImage(ctx)
        if out_image is None:
            return None

        provider = Quartz.CGImageGetDataProvider(out_image)
        raw_data = Quartz.CGDataProviderCopyData(provider)
        if raw_data is None:
            return None

        arr = np.frombuffer(raw_data, dtype=np.uint8).reshape((height, bpr // 4, 4))
        arr = arr[:, :width, :]

        # Context format is RGBA -> convert to BGR for OpenCV
        bgr = arr[:, :, [2, 1, 0]]
        return np.ascontiguousarray(bgr)

    def save_debug_screenshot(self, image: np.ndarray, window_id: int) -> None:
        """Save a screenshot to disk for debugging."""
        if self._debug_dir is None:
            self._debug_dir = Path("debug_screenshots")
            self._debug_dir.mkdir(parents=True, exist_ok=True)

        import cv2

        ts = int(time.time() * 1000)
        path = self._debug_dir / f"win_{window_id}_{ts}.png"
        cv2.imwrite(str(path), image)
        logger.debug("Saved debug screenshot: %s", path)
