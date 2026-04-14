"""Hand state machine -- tracks the lifecycle of a poker hand.

Processes each captured frame, extracts the current table state, detects
transitions between hand phases, and emits completed HandModel objects for
serialization.
"""

from __future__ import annotations

import logging
import time
from enum import Enum, auto

import numpy as np

from iggy.hand.hand_model import (
    Action,
    ActionType,
    HandModel,
    PlayerState,
    Street,
)
from iggy.hand.action_tracker import ActionTracker, SeatSnapshot, TableSnapshot
from iggy.vision.card_reader import CardReader
from iggy.vision.text_reader import TextReader
from iggy.vision.table_regions import TableLayout
from iggy.writer.file_manager import FileManager

logger = logging.getLogger(__name__)

_hand_counter = 0


def _next_hand_id() -> int:
    global _hand_counter
    _hand_counter += 1
    return int(time.time() * 1000) + _hand_counter


class Phase(Enum):
    WAITING = auto()
    NEW_HAND = auto()
    PREFLOP = auto()
    FLOP = auto()
    TURN = auto()
    RIVER = auto()
    SHOWDOWN = auto()
    COMPLETE = auto()


_PHASE_TO_STREET = {
    Phase.PREFLOP: Street.PREFLOP,
    Phase.FLOP: Street.FLOP,
    Phase.TURN: Street.TURN,
    Phase.RIVER: Street.RIVER,
    Phase.SHOWDOWN: Street.SHOWDOWN,
}


class HandStateMachine:
    """Processes frames from one table window and tracks hands."""

    def __init__(
        self,
        table_id: int,
        table_name: str,
        hero_name: str,
        table_size: str,
        regions: TableLayout,
        card_reader: CardReader,
        text_reader: TextReader,
        file_manager: FileManager,
    ):
        self._table_id = table_id
        self._table_name = table_name
        self._hero_name = hero_name
        self._table_size = table_size
        self._regions = regions
        self._card_reader = card_reader
        self._text_reader = text_reader
        self._file_manager = file_manager

        self._phase = Phase.WAITING
        self._hand: HandModel | None = None
        self._action_tracker = ActionTracker()
        self._prev_board_count = 0
        self._prev_hero_cards: list[str | None] = []
        self._idle_frames = 0
        self._max_idle = 30

    def process_frame(self, frame: np.ndarray) -> None:
        """Process a single captured frame and update the hand state."""
        h, w = frame.shape[:2]
        snapshot = self._extract_snapshot(frame, w, h)

        if self._phase == Phase.WAITING:
            self._check_for_new_hand(snapshot, w, h, frame)
        elif self._phase in (Phase.PREFLOP, Phase.FLOP, Phase.TURN, Phase.RIVER):
            self._process_active_hand(snapshot, w, h, frame)
        elif self._phase == Phase.SHOWDOWN:
            self._process_showdown(snapshot, w, h, frame)
        elif self._phase == Phase.COMPLETE:
            self._finalize_hand()
            self._phase = Phase.WAITING

    def _extract_snapshot(self, frame: np.ndarray, w: int, h: int) -> TableSnapshot:
        """Extract a TableSnapshot from the current frame."""
        seats: dict[int, SeatSnapshot] = {}

        for seat_num, seat_region in self._regions.seats.items():
            stack = self._text_reader.read_amount_from_region(
                frame, seat_region.stack, w, h
            )
            bet = self._text_reader.read_amount_from_region(
                frame, seat_region.bet, w, h
            )
            cards = self._card_reader.read_cards_from_regions(
                frame, seat_region.cards, w, h
            )
            has_cards = any(c is not None for c in cards)

            seats[seat_num] = SeatSnapshot(
                seat=seat_num,
                stack=stack,
                bet=bet,
                has_cards=has_cards,
                cards=cards,
            )

        board_cards = self._card_reader.read_cards_from_regions(
            frame, self._regions.community_cards, w, h
        )
        board_count = sum(1 for c in board_cards if c is not None and c != "__")

        pot = self._text_reader.read_amount_from_region(
            frame, self._regions.pot, w, h
        )

        return TableSnapshot(
            seats=seats,
            pot=pot or 0.0,
            board=[c for c in board_cards if c is not None and c != "__"],
            board_count=board_count,
        )

    def _check_for_new_hand(
        self, snapshot: TableSnapshot, w: int, h: int, frame: np.ndarray
    ) -> None:
        """Detect when a new hand begins (hero receives hole cards)."""
        hero_seat = self._find_hero_seat(snapshot)
        if hero_seat is None:
            return

        hero_snap = snapshot.seats.get(hero_seat)
        if hero_snap is None:
            return

        hero_cards = hero_snap.cards or []
        real_cards = [c for c in hero_cards if c is not None and c != "__"]

        if len(real_cards) >= 2 and real_cards != self._prev_hero_cards:
            logger.info("New hand detected! Hero cards: %s", real_cards)
            self._start_new_hand(snapshot, hero_seat, real_cards)
            self._prev_hero_cards = real_cards

    def _find_hero_seat(self, snapshot: TableSnapshot) -> int | None:
        """Find which seat has face-up cards (hero's seat).

        On Ignition, only the hero's cards are face-up; opponents show card backs.
        """
        for seat_num, seat_snap in snapshot.seats.items():
            if not seat_snap.cards:
                continue
            real_cards = [c for c in seat_snap.cards if c is not None and c != "__"]
            if len(real_cards) >= 2:
                return seat_num
        return None

    def _start_new_hand(
        self, snapshot: TableSnapshot, hero_seat: int, hero_cards: list[str]
    ) -> None:
        """Initialize a new HandModel."""
        hand = HandModel(
            hand_id=_next_hand_id(),
            table_name=self._table_name,
            table_size=self._regions.num_seats,
            timestamp=time.time(),
            hero_seat=hero_seat,
        )

        for seat_num, seat_snap in snapshot.seats.items():
            if not seat_snap.has_cards and (seat_snap.stack is None or seat_snap.stack == 0):
                continue

            is_hero = seat_num == hero_seat
            name = self._hero_name if is_hero else f"Player{seat_num}"
            cards = hero_cards if is_hero else []

            hand.players[seat_num] = PlayerState(
                seat=seat_num,
                name=name,
                stack=seat_snap.stack or 0.0,
                cards=cards,
                is_hero=is_hero,
            )

        self._infer_blinds_and_button(hand, snapshot)

        hand.actions.append(Action(
            seat=self._find_sb_seat(hand),
            action_type=ActionType.POST_SB,
            amount=hand.small_blind,
            street=Street.PREFLOP,
        ))
        hand.actions.append(Action(
            seat=self._find_bb_seat(hand),
            action_type=ActionType.POST_BB,
            amount=hand.big_blind,
            street=Street.PREFLOP,
        ))

        self._hand = hand
        self._phase = Phase.PREFLOP
        self._action_tracker.reset()
        self._action_tracker.current_street = Street.PREFLOP
        self._prev_board_count = 0
        self._idle_frames = 0
        logger.info(
            "Hand #%d started -- %d players, blinds $%.2f/$%.2f",
            hand.hand_id, len(hand.players), hand.small_blind, hand.big_blind,
        )

    def _infer_blinds_and_button(self, hand: HandModel, snapshot: TableSnapshot) -> None:
        """Infer blind amounts and button position from the snapshot."""
        bet_amounts: list[tuple[int, float]] = []
        for seat_num, seat_snap in snapshot.seats.items():
            if seat_snap.bet and seat_snap.bet > 0 and seat_num in hand.players:
                bet_amounts.append((seat_num, seat_snap.bet))

        bet_amounts.sort(key=lambda x: x[1])

        if len(bet_amounts) >= 2:
            hand.small_blind = bet_amounts[0][1]
            hand.big_blind = bet_amounts[1][1]
        elif len(bet_amounts) == 1:
            hand.big_blind = bet_amounts[0][1]
            hand.small_blind = hand.big_blind / 2
        else:
            hand.big_blind = 0.50
            hand.small_blind = 0.25

        if bet_amounts:
            sb_seat = bet_amounts[0][0]
            seats_sorted = sorted(hand.players.keys())
            if seats_sorted:
                sb_idx = seats_sorted.index(sb_seat) if sb_seat in seats_sorted else 0
                btn_idx = (sb_idx - 1) % len(seats_sorted)
                hand.button_seat = seats_sorted[btn_idx]

    def _find_sb_seat(self, hand: HandModel) -> int:
        seats = sorted(hand.players.keys())
        if not seats:
            return 1
        btn_idx = seats.index(hand.button_seat) if hand.button_seat in seats else 0
        sb_idx = (btn_idx + 1) % len(seats)
        return seats[sb_idx]

    def _find_bb_seat(self, hand: HandModel) -> int:
        seats = sorted(hand.players.keys())
        if not seats:
            return 2
        btn_idx = seats.index(hand.button_seat) if hand.button_seat in seats else 0
        bb_idx = (btn_idx + 2) % len(seats)
        return seats[bb_idx]

    def _process_active_hand(
        self, snapshot: TableSnapshot, w: int, h: int, frame: np.ndarray
    ) -> None:
        """Process frames during an active hand (preflop through river)."""
        if self._hand is None:
            self._phase = Phase.WAITING
            return

        new_street = self._action_tracker.detect_street_change(
            self._prev_board_count, snapshot.board_count
        )
        if new_street is not None:
            self._action_tracker.current_street = new_street
            if new_street == Street.FLOP:
                self._phase = Phase.FLOP
            elif new_street == Street.TURN:
                self._phase = Phase.TURN
            elif new_street == Street.RIVER:
                self._phase = Phase.RIVER

            if snapshot.board:
                self._hand.board = [c for c in snapshot.board if c]

            logger.info("Street change -> %s, board: %s", new_street.name, self._hand.board)

        self._prev_board_count = snapshot.board_count

        actions = self._action_tracker.update(snapshot)
        for action in actions:
            self._hand.actions.append(action)
            player = self._hand.players.get(action.seat)
            pname = player.name if player else f"Seat{action.seat}"
            logger.debug("Action: %s %s $%.2f", pname, action.action_type.value, action.amount)

        if snapshot.pot:
            self._hand.pot = max(self._hand.pot, snapshot.pot)

        active_with_cards = sum(
            1 for s in snapshot.seats.values()
            if s.has_cards
        )

        if active_with_cards <= 1 and self._idle_frames > 3:
            self._phase = Phase.SHOWDOWN
            return

        if actions:
            self._idle_frames = 0
        else:
            self._idle_frames += 1

        if self._idle_frames > self._max_idle:
            logger.warning("Hand #%d timed out (too many idle frames)", self._hand.hand_id)
            self._phase = Phase.COMPLETE

    def _process_showdown(
        self, snapshot: TableSnapshot, w: int, h: int, frame: np.ndarray
    ) -> None:
        """Process the showdown: detect revealed cards, determine winners."""
        if self._hand is None:
            self._phase = Phase.WAITING
            return

        for seat_num, seat_snap in snapshot.seats.items():
            if seat_num not in self._hand.players:
                continue
            player = self._hand.players[seat_num]
            if player.is_hero:
                continue
            if seat_snap.cards:
                revealed = [c for c in seat_snap.cards if c is not None and c != "__"]
                if revealed and not player.cards:
                    player.cards = revealed
                    self._hand.actions.append(Action(
                        seat=seat_num,
                        action_type=ActionType.SHOW,
                        street=Street.SHOWDOWN,
                    ))

        collect_actions = [a for a in self._hand.actions if a.action_type == ActionType.COLLECT]
        if not collect_actions:
            for seat_num, seat_snap in snapshot.seats.items():
                if seat_num not in self._hand.players:
                    continue
                player = self._hand.players[seat_num]
                prev_stack = player.stack
                curr_stack = seat_snap.stack or 0
                if curr_stack > prev_stack + self._hand.big_blind:
                    winnings = curr_stack - prev_stack
                    self._hand.actions.append(Action(
                        seat=seat_num,
                        action_type=ActionType.COLLECT,
                        amount=winnings + sum(
                            a.amount for a in self._hand.actions
                            if a.seat == seat_num and a.action_type in (
                                ActionType.POST_SB, ActionType.POST_BB,
                                ActionType.CALL, ActionType.BET, ActionType.RAISE,
                                ActionType.ALL_IN,
                            )
                        ),
                        street=Street.SHOWDOWN,
                    ))

        self._idle_frames += 1
        if self._idle_frames > 5:
            self._phase = Phase.COMPLETE

    def _finalize_hand(self) -> None:
        """Write the completed hand to disk."""
        if self._hand is None:
            return

        if len(self._hand.actions) < 3:
            logger.debug("Hand #%d too short, discarding", self._hand.hand_id)
            self._hand = None
            self._prev_hero_cards = []
            return

        self._hand.is_complete = True
        self._file_manager.write_hand(self._hand)
        logger.info(
            "Hand #%d complete -- pot $%.2f, %d actions",
            self._hand.hand_id, self._hand.total_pot(), len(self._hand.actions),
        )
        self._hand = None
        self._prev_hero_cards = []
