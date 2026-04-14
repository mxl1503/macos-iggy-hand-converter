"""Region-of-interest definitions for Ignition table layouts.

All coordinates are expressed as fractions of the table window dimensions
(0.0 to 1.0) so they scale across resolutions.  Each region is a dict with
keys: x, y, w, h  (all floats in [0, 1]).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Region:
    """A rectangular region expressed as fractions of window width/height."""
    x: float
    y: float
    w: float
    h: float

    def to_pixels(self, win_w: int, win_h: int) -> tuple[int, int, int, int]:
        """Convert to (x, y, width, height) in pixels."""
        px = int(self.x * win_w)
        py = int(self.y * win_h)
        pw = int(self.w * win_w)
        ph = int(self.h * win_h)
        return px, py, pw, ph

    def crop(self, image: "np.ndarray", win_w: int, win_h: int) -> "np.ndarray":
        """Extract this region from an image array."""
        px, py, pw, ph = self.to_pixels(win_w, win_h)
        return image[py : py + ph, px : px + pw]


@dataclass
class SeatRegions:
    """Regions for a single player seat."""
    stack: Region
    bet: Region
    cards: list[Region] = field(default_factory=list)
    action_label: Region | None = None
    dealer_button: Region | None = None


@dataclass
class TableLayout:
    """Full table layout: community cards, pot, and per-seat regions."""
    seats: dict[int, SeatRegions]
    community_cards: list[Region]
    pot: Region
    num_seats: int

    def seat_numbers(self) -> list[int]:
        return sorted(self.seats.keys())


# ---------------------------------------------------------------------------
# Ignition 6-max default layout (fractional coordinates)
#
# Seat numbering follows clockwise from bottom-center:
#   Seat 1 = bottom-center (Hero default)
#   Seat 2 = bottom-right
#   Seat 3 = top-right
#   Seat 4 = top-center
#   Seat 5 = top-left
#   Seat 6 = bottom-left
# ---------------------------------------------------------------------------

# Coordinates measured from a real Ignition 6-max Zone Poker table.
# Layout: cards sit above the avatar, stack text is next to the avatar.
_6MAX_SEATS: dict[int, SeatRegions] = {
    # Seat 1: bottom-center (hero)
    1: SeatRegions(
        stack=Region(0.44, 0.71, 0.13, 0.05),
        bet=Region(0.42, 0.53, 0.10, 0.04),
        cards=[Region(0.46, 0.58, 0.047, 0.10), Region(0.50, 0.58, 0.047, 0.10)],
        dealer_button=Region(0.54, 0.60, 0.03, 0.04),
    ),
    # Seat 2: bottom-right
    2: SeatRegions(
        stack=Region(0.73, 0.61, 0.14, 0.05),
        bet=Region(0.61, 0.55, 0.10, 0.04),
        cards=[Region(0.76, 0.50, 0.042, 0.10), Region(0.81, 0.50, 0.042, 0.10)],
        dealer_button=Region(0.72, 0.56, 0.03, 0.04),
    ),
    # Seat 3: top-right (cards above avatar)
    3: SeatRegions(
        stack=Region(0.73, 0.30, 0.14, 0.05),
        bet=Region(0.61, 0.38, 0.10, 0.04),
        cards=[Region(0.76, 0.13, 0.042, 0.10), Region(0.81, 0.13, 0.042, 0.10)],
        dealer_button=Region(0.72, 0.35, 0.03, 0.04),
    ),
    # Seat 4: top-center (cards above avatar)
    4: SeatRegions(
        stack=Region(0.45, 0.24, 0.13, 0.05),
        bet=Region(0.44, 0.32, 0.10, 0.04),
        cards=[Region(0.46, 0.09, 0.042, 0.10), Region(0.50, 0.09, 0.042, 0.10)],
        dealer_button=Region(0.55, 0.22, 0.03, 0.04),
    ),
    # Seat 5: top-left (cards above avatar)
    5: SeatRegions(
        stack=Region(0.18, 0.30, 0.14, 0.05),
        bet=Region(0.28, 0.38, 0.10, 0.04),
        cards=[Region(0.15, 0.13, 0.042, 0.10), Region(0.20, 0.13, 0.042, 0.10)],
        dealer_button=Region(0.25, 0.35, 0.03, 0.04),
    ),
    # Seat 6: bottom-left
    6: SeatRegions(
        stack=Region(0.18, 0.61, 0.14, 0.05),
        bet=Region(0.28, 0.55, 0.10, 0.04),
        cards=[Region(0.15, 0.50, 0.042, 0.10), Region(0.20, 0.50, 0.042, 0.10)],
        dealer_button=Region(0.25, 0.56, 0.03, 0.04),
    ),
}

_6MAX_COMMUNITY = [
    Region(0.365, 0.44, 0.048, 0.11),
    Region(0.415, 0.44, 0.048, 0.11),
    Region(0.465, 0.44, 0.048, 0.11),
    Region(0.515, 0.44, 0.048, 0.11),
    Region(0.565, 0.44, 0.048, 0.11),
]

_6MAX_POT = Region(0.38, 0.33, 0.24, 0.06)

LAYOUT_6MAX = TableLayout(
    seats=_6MAX_SEATS,
    community_cards=_6MAX_COMMUNITY,
    pot=_6MAX_POT,
    num_seats=6,
)

# ---------------------------------------------------------------------------
# 9-max (placeholder -- same structure, approximate positions)
# ---------------------------------------------------------------------------

_9MAX_SEATS: dict[int, SeatRegions] = {
    i: SeatRegions(
        stack=Region(0.10 + (i - 1) * 0.08, 0.80 if i <= 3 or i >= 8 else 0.15, 0.14, 0.04),
        bet=Region(0.12 + (i - 1) * 0.08, 0.65 if i <= 3 or i >= 8 else 0.28, 0.10, 0.04),
        cards=[
            Region(0.12 + (i - 1) * 0.08, 0.70 if i <= 3 or i >= 8 else 0.08, 0.04, 0.06),
            Region(0.17 + (i - 1) * 0.08, 0.70 if i <= 3 or i >= 8 else 0.08, 0.04, 0.06),
        ],
    )
    for i in range(1, 10)
}

LAYOUT_9MAX = TableLayout(
    seats=_9MAX_SEATS,
    community_cards=_6MAX_COMMUNITY,
    pot=_6MAX_POT,
    num_seats=9,
)

# ---------------------------------------------------------------------------
# Heads-up
# ---------------------------------------------------------------------------

_HU_SEATS: dict[int, SeatRegions] = {
    1: SeatRegions(
        stack=Region(0.42, 0.82, 0.16, 0.04),
        bet=Region(0.44, 0.68, 0.12, 0.04),
        cards=[Region(0.45, 0.72, 0.04, 0.06), Region(0.50, 0.72, 0.04, 0.06)],
        dealer_button=Region(0.39, 0.74, 0.03, 0.03),
    ),
    2: SeatRegions(
        stack=Region(0.42, 0.12, 0.16, 0.04),
        bet=Region(0.44, 0.26, 0.12, 0.04),
        cards=[Region(0.45, 0.06, 0.04, 0.06), Region(0.50, 0.06, 0.04, 0.06)],
        dealer_button=Region(0.57, 0.20, 0.03, 0.03),
    ),
}

LAYOUT_HU = TableLayout(
    seats=_HU_SEATS,
    community_cards=_6MAX_COMMUNITY,
    pot=_6MAX_POT,
    num_seats=2,
)


def get_table_regions(table_size: str) -> TableLayout:
    layouts = {
        "6max": LAYOUT_6MAX,
        "9max": LAYOUT_9MAX,
        "hu": LAYOUT_HU,
    }
    layout = layouts.get(table_size)
    if layout is None:
        raise ValueError(f"Unknown table size {table_size!r}, expected one of {list(layouts)}")
    return layout
