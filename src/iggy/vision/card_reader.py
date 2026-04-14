"""Card recognition via OpenCV template matching.

Each card is represented as a short string: rank + suit, e.g. "As", "Kh", "2d".
Ranks: 2-9, T, J, Q, K, A
Suits: s (spades), h (hearts), d (diamonds), c (clubs)
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A"]
SUITS = ["c", "d", "h", "s"]
ALL_CARDS = [f"{r}{s}" for r in RANKS for s in SUITS]

TEMPLATE_DIR = Path(__file__).parent / "templates"

MATCH_THRESHOLD = 0.80
CARD_BACK_THRESHOLD = 0.75


class CardReader:
    """Recognises playing cards via template matching."""

    def __init__(self, template_dir: Path | None = None):
        self._template_dir = template_dir or TEMPLATE_DIR
        self._templates: dict[str, np.ndarray] = {}
        self._card_back: np.ndarray | None = None
        self._loaded = False

    def _load_templates(self) -> None:
        if self._loaded:
            return
        self._loaded = True

        if not self._template_dir.is_dir():
            logger.warning(
                "Card template directory not found: %s. "
                "Card recognition will fall back to OCR. "
                "Run calibration mode to capture templates.",
                self._template_dir,
            )
            return

        for card in ALL_CARDS:
            path = self._template_dir / f"{card}.png"
            if path.exists():
                img = cv2.imread(str(path), cv2.IMREAD_COLOR)
                if img is not None:
                    self._templates[card] = img

        back_path = self._template_dir / "back.png"
        if back_path.exists():
            self._card_back = cv2.imread(str(back_path), cv2.IMREAD_COLOR)

        logger.info("Loaded %d card templates", len(self._templates))

    def identify_card(self, card_image: np.ndarray) -> str | None:
        """Identify a card from a cropped image of a single card.

        Returns the card string (e.g. "Ah") or None if unrecognised.
        """
        self._load_templates()

        if not self._templates:
            return self._identify_card_by_color(card_image)

        best_score = 0.0
        best_card: str | None = None

        h, w = card_image.shape[:2]

        for card_name, template in self._templates.items():
            tmpl = cv2.resize(template, (w, h))
            result = cv2.matchTemplate(card_image, tmpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(result)
            if max_val > best_score:
                best_score = max_val
                best_card = card_name

        if best_score >= MATCH_THRESHOLD:
            return best_card

        logger.debug("Best template match %.3f < threshold %.3f", best_score, MATCH_THRESHOLD)
        return None

    def is_card_back(self, card_image: np.ndarray) -> bool:
        """Check if the image shows a face-down card."""
        self._load_templates()

        if self._card_back is not None:
            h, w = card_image.shape[:2]
            tmpl = cv2.resize(self._card_back, (w, h))
            result = cv2.matchTemplate(card_image, tmpl, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, _ = cv2.minMaxLoc(result)
            return max_val >= CARD_BACK_THRESHOLD

        return self._is_uniform_color(card_image)

    def is_empty_slot(self, card_image: np.ndarray) -> bool:
        """Check if the region has no card (just table felt)."""
        std = np.std(card_image)
        mean_brightness = np.mean(card_image)
        return std < 15 and mean_brightness > 50

    def _identify_card_by_color(self, card_image: np.ndarray) -> str | None:
        """Fallback: attempt identification via dominant colours (very rough)."""
        if card_image.size == 0:
            return None

        hsv = cv2.cvtColor(card_image, cv2.COLOR_BGR2HSV)
        mean_brightness = np.mean(hsv[:, :, 2])

        if mean_brightness < 60:
            return None

        return None

    def _is_uniform_color(self, image: np.ndarray) -> bool:
        """Heuristic: a card back is a region of near-uniform dark colour."""
        if image.size == 0:
            return False
        std = np.std(image)
        mean_val = np.mean(image)
        return std < 25 and mean_val < 120

    def read_cards_from_regions(
        self,
        frame: np.ndarray,
        regions: list["Region"],
        win_w: int,
        win_h: int,
    ) -> list[str | None]:
        """Read cards from a list of regions in a frame.

        Returns a list of card strings or None for each region.
        """
        results: list[str | None] = []
        for region in regions:
            crop = region.crop(frame, win_w, win_h)
            if crop.size == 0:
                results.append(None)
                continue

            if self.is_empty_slot(crop):
                results.append(None)
            elif self.is_card_back(crop):
                results.append("__")
            else:
                results.append(self.identify_card(crop))

        return results
