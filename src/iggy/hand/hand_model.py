"""Data model for a single poker hand."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, auto


class Street(Enum):
    PREFLOP = auto()
    FLOP = auto()
    TURN = auto()
    RIVER = auto()
    SHOWDOWN = auto()


class ActionType(Enum):
    POST_SB = "posts small blind"
    POST_BB = "posts big blind"
    FOLD = "folds"
    CHECK = "checks"
    CALL = "calls"
    BET = "bets"
    RAISE = "raises"
    ALL_IN = "all-in"
    UNCALLED_BET = "uncalled bet"
    COLLECT = "collected"
    SHOW = "shows"
    MUCK = "mucks"


@dataclass
class Action:
    seat: int
    action_type: ActionType
    amount: float = 0.0
    raise_to: float = 0.0
    street: Street = Street.PREFLOP


@dataclass
class PlayerState:
    seat: int
    name: str
    stack: float = 0.0
    cards: list[str] = field(default_factory=list)
    is_hero: bool = False
    is_sitting_out: bool = False
    current_bet: float = 0.0
    has_folded: bool = False
    is_all_in: bool = False

    def reset_street(self) -> None:
        self.current_bet = 0.0


@dataclass
class HandModel:
    """Represents a complete poker hand ready for serialization."""

    hand_id: int = 0
    table_name: str = ""
    table_size: int = 6
    timestamp: float = field(default_factory=time.time)

    small_blind: float = 0.0
    big_blind: float = 0.0
    ante: float = 0.0

    button_seat: int = 0
    hero_seat: int = 0

    players: dict[int, PlayerState] = field(default_factory=dict)
    actions: list[Action] = field(default_factory=list)

    board: list[str] = field(default_factory=list)
    pot: float = 0.0

    is_complete: bool = False

    def active_players(self) -> list[PlayerState]:
        return [p for p in self.players.values() if not p.is_sitting_out]

    def seated_players(self) -> list[PlayerState]:
        return sorted(self.players.values(), key=lambda p: p.seat)

    def actions_for_street(self, street: Street) -> list[Action]:
        return [a for a in self.actions if a.street == street]

    def flop(self) -> list[str]:
        return self.board[:3] if len(self.board) >= 3 else []

    def turn(self) -> str | None:
        return self.board[3] if len(self.board) >= 4 else None

    def river(self) -> str | None:
        return self.board[4] if len(self.board) >= 5 else None

    def total_pot(self) -> float:
        if self.pot > 0:
            return self.pot
        collected = sum(a.amount for a in self.actions if a.action_type == ActionType.COLLECT)
        return collected if collected > 0 else 0.0

    def winners(self) -> list[tuple[int, float]]:
        return [
            (a.seat, a.amount)
            for a in self.actions
            if a.action_type == ActionType.COLLECT
        ]
