"""OCR for chip stacks, pot amounts, and bet sizes using macOS Vision framework."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

import Quartz
import Vision
import Foundation

if TYPE_CHECKING:
    from iggy.vision.table_regions import Region

logger = logging.getLogger(__name__)

_MONEY_RE = re.compile(r"\$?([\d,]+\.?\d*)")


class TextReader:
    """Read text from image regions using Apple Vision framework OCR."""

    def __init__(self):
        self._recognition_level = Vision.VNRequestTextRecognitionLevelAccurate

    def read_text(self, image: np.ndarray) -> str:
        """Read all text from a BGR numpy image and return as a single string."""
        if image.size == 0:
            return ""

        rgb = image[:, :, ::-1]
        pil_image = Image.fromarray(rgb)
        cg_image = self._pil_to_cgimage(pil_image)
        if cg_image is None:
            return ""

        handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(
            cg_image, None
        )

        request = Vision.VNRecognizeTextRequest.alloc().init()
        request.setRecognitionLevel_(self._recognition_level)
        request.setUsesLanguageCorrection_(False)

        success, error = handler.performRequests_error_([request], None)
        if not success:
            logger.debug("Vision OCR error: %s", error)
            return ""

        results = request.results()
        if not results:
            return ""

        texts = []
        for observation in results:
            candidate = observation.topCandidates_(1)
            if candidate:
                texts.append(candidate[0].string())

        return " ".join(texts)

    def read_dollar_amount(self, image: np.ndarray) -> float | None:
        """Read a dollar amount (e.g. '$12.50' or '12.50') from an image region."""
        text = self.read_text(image)
        if not text:
            return None

        text = text.replace(" ", "").replace(",", "")
        match = _MONEY_RE.search(text)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                return None
        return None

    def read_integer(self, image: np.ndarray) -> int | None:
        """Read an integer value from an image region."""
        text = self.read_text(image)
        if not text:
            return None

        text = text.replace(" ", "").replace(",", "")
        digits = re.sub(r"[^\d]", "", text)
        if digits:
            try:
                return int(digits)
            except ValueError:
                return None
        return None

    def read_from_region(
        self, frame: np.ndarray, region: "Region", win_w: int, win_h: int
    ) -> str:
        """Read text from a specific region of a frame."""
        crop = region.crop(frame, win_w, win_h)
        return self.read_text(crop)

    def read_amount_from_region(
        self, frame: np.ndarray, region: "Region", win_w: int, win_h: int
    ) -> float | None:
        """Read a dollar amount from a specific region of a frame."""
        crop = region.crop(frame, win_w, win_h)
        return self.read_dollar_amount(crop)

    @staticmethod
    def _pil_to_cgimage(pil_image: Image.Image) -> object | None:
        """Convert a PIL Image to a CGImage for Vision framework processing."""
        width, height = pil_image.size

        if pil_image.mode != "RGBA":
            pil_image = pil_image.convert("RGBA")

        raw_data = pil_image.tobytes()
        data_provider = Quartz.CGDataProviderCreateWithData(None, raw_data, len(raw_data), None)

        if data_provider is None:
            return None

        color_space = Quartz.CGColorSpaceCreateDeviceRGB()
        cg_image = Quartz.CGImageCreate(
            width,
            height,
            8,                             # bits per component
            32,                            # bits per pixel
            width * 4,                     # bytes per row
            color_space,
            Quartz.kCGImageAlphaPremultipliedLast,
            data_provider,
            None,                          # decode array
            False,                         # should interpolate
            Quartz.kCGRenderingIntentDefault,
        )
        return cg_image
