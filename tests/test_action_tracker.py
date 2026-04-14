"""Tests for the action tracker."""

from iggy.hand.action_tracker import ActionTracker, SeatSnapshot, TableSnapshot
from iggy.hand.hand_model import ActionType, Street


def _snap(seats: dict[int, tuple[float, float, bool]],
          pot: float = 0.0, board_count: int = 0) -> TableSnapshot:
    """Convenience: seats is {seat_num: (stack, bet, has_cards)}."""
    return TableSnapshot(
        seats={
            s: SeatSnapshot(seat=s, stack=stk, bet=bet, has_cards=hc)
            for s, (stk, bet, hc) in seats.items()
        },
        pot=pot,
        board_count=board_count,
    )


def test_detect_fold():
    tracker = ActionTracker()
    s1 = _snap({1: (50.0, 0.0, True), 2: (50.0, 0.0, True)})
    tracker.update(s1)

    s2 = _snap({1: (50.0, 0.0, False), 2: (50.0, 0.0, True)})
    actions = tracker.update(s2)

    assert len(actions) == 1
    assert actions[0].action_type == ActionType.FOLD
    assert actions[0].seat == 1


def test_detect_bet():
    tracker = ActionTracker()
    s1 = _snap({1: (50.0, 0.0, True), 2: (50.0, 0.0, True)})
    tracker.update(s1)

    s2 = _snap({1: (48.0, 2.0, True), 2: (50.0, 0.0, True)})
    actions = tracker.update(s2)

    bet_actions = [a for a in actions if a.action_type in (ActionType.BET, ActionType.RAISE)]
    assert len(bet_actions) == 1
    assert bet_actions[0].seat == 1


def test_detect_street_change_flop():
    tracker = ActionTracker()
    new_street = tracker.detect_street_change(0, 3)
    assert new_street == Street.FLOP


def test_detect_street_change_turn():
    tracker = ActionTracker()
    new_street = tracker.detect_street_change(3, 4)
    assert new_street == Street.TURN


def test_detect_street_change_river():
    tracker = ActionTracker()
    new_street = tracker.detect_street_change(4, 5)
    assert new_street == Street.RIVER


def test_no_street_change():
    tracker = ActionTracker()
    assert tracker.detect_street_change(3, 3) is None
    assert tracker.detect_street_change(0, 0) is None
