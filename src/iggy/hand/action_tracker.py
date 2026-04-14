"""Detect player actions by comparing consecutive frames.

This module analyses differences between successive table snapshots to
infer what action each player took (fold, call, raise, etc.).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from iggy.hand.hand_model import Action, ActionType, Street

logger = logging.getLogger(__name__)


@dataclass
class SeatSnapshot:
    """Snapshot of a single seat's observable state at one moment."""
    seat: int
    stack: float | None = None
    bet: float | None = None
    has_cards: bool = False
    cards: list[str | None] | None = None


@dataclass
class TableSnapshot:
    """Snapshot of the entire table's observable state at one moment."""
    seats: dict[int, SeatSnapshot]
    pot: float = 0.0
    board: list[str | None] | None = None
    board_count: int = 0


class ActionTracker:
    """Infer player actions by comparing two consecutive TableSnapshots."""

    def __init__(self):
        self._current_street = Street.PREFLOP
        self._last_snapshot: TableSnapshot | None = None
        self._pending_actions: list[Action] = []

    def reset(self) -> None:
        self._current_street = Street.PREFLOP
        self._last_snapshot = None
        self._pending_actions.clear()

    @property
    def current_street(self) -> Street:
        return self._current_street

    @current_street.setter
    def current_street(self, value: Street) -> None:
        self._current_street = value

    def update(self, snapshot: TableSnapshot) -> list[Action]:
        """Compare snapshot with previous and return inferred actions."""
        actions: list[Action] = []

        if self._last_snapshot is None:
            self._last_snapshot = snapshot
            return actions

        prev = self._last_snapshot

        for seat_num, curr_seat in snapshot.seats.items():
            prev_seat = prev.seats.get(seat_num)
            if prev_seat is None:
                continue

            if prev_seat.has_cards and not curr_seat.has_cards:
                actions.append(Action(
                    seat=seat_num,
                    action_type=ActionType.FOLD,
                    street=self._current_street,
                ))
                continue

            prev_bet = prev_seat.bet or 0.0
            curr_bet = curr_seat.bet or 0.0
            prev_stack = prev_seat.stack or 0.0
            curr_stack = curr_seat.stack or 0.0

            if curr_bet > prev_bet and curr_stack < prev_stack:
                bet_increase = curr_bet - prev_bet

                if curr_stack == 0 or abs(curr_stack) < 0.01:
                    actions.append(Action(
                        seat=seat_num,
                        action_type=ActionType.ALL_IN,
                        amount=prev_stack,
                        raise_to=curr_bet,
                        street=self._current_street,
                    ))
                else:
                    any_previous_bet = any(
                        s.bet and s.bet > 0
                        for sn, s in prev.seats.items()
                        if sn != seat_num
                    )
                    has_outstanding_bet = any(
                        s.bet and s.bet > prev_bet
                        for sn, s in prev.seats.items()
                        if sn != seat_num
                    )

                    if has_outstanding_bet and abs(bet_increase - (max(
                        (s.bet or 0) for s in prev.seats.values()
                    ) - prev_bet)) < 0.01:
                        actions.append(Action(
                            seat=seat_num,
                            action_type=ActionType.CALL,
                            amount=bet_increase,
                            street=self._current_street,
                        ))
                    elif any_previous_bet or self._current_street == Street.PREFLOP:
                        actions.append(Action(
                            seat=seat_num,
                            action_type=ActionType.RAISE,
                            amount=bet_increase,
                            raise_to=curr_bet,
                            street=self._current_street,
                        ))
                    else:
                        actions.append(Action(
                            seat=seat_num,
                            action_type=ActionType.BET,
                            amount=bet_increase,
                            street=self._current_street,
                        ))

            elif (curr_bet == prev_bet and curr_stack == prev_stack
                  and curr_seat.has_cards and prev_seat.has_cards):
                pass

        self._last_snapshot = snapshot
        return actions

    def detect_street_change(self, prev_board_count: int, curr_board_count: int) -> Street | None:
        """Return the new street if community cards changed, else None."""
        if curr_board_count == 3 and prev_board_count < 3:
            return Street.FLOP
        elif curr_board_count == 4 and prev_board_count < 4:
            return Street.TURN
        elif curr_board_count == 5 and prev_board_count < 5:
            return Street.RIVER
        return None
