"""Tests for the PokerStars format writer."""

from iggy.hand.hand_model import (
    Action,
    ActionType,
    HandModel,
    PlayerState,
    Street,
)
from iggy.writer.pokerstars_format import format_hand


def _make_simple_hand() -> HandModel:
    """Preflop fold-around hand."""
    hand = HandModel(
        hand_id=3589791199,
        table_name="Ignition-1232",
        table_size=6,
        timestamp=1523108080.0,  # 2018-04-07 13:54:40 UTC
        small_blind=0.25,
        big_blind=0.50,
        button_seat=3,
        hero_seat=2,
    )
    hand.players = {
        1: PlayerState(seat=1, name="Player1", stack=19.58),
        2: PlayerState(seat=2, name="Hero", stack=49.50, cards=["5c", "9d"], is_hero=True),
        3: PlayerState(seat=3, name="Player3", stack=58.62),
        4: PlayerState(seat=4, name="Player4", stack=9.91),
        5: PlayerState(seat=5, name="Player5", stack=60.27),
        6: PlayerState(seat=6, name="Player6", stack=47.42),
    }
    hand.actions = [
        Action(seat=4, action_type=ActionType.POST_SB, amount=0.25, street=Street.PREFLOP),
        Action(seat=5, action_type=ActionType.POST_BB, amount=0.50, street=Street.PREFLOP),
        Action(seat=6, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=1, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=2, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=3, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=4, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=5, action_type=ActionType.COLLECT, amount=0.50, street=Street.SHOWDOWN),
    ]
    hand.pot = 0.50
    return hand


def test_format_contains_header():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "PokerStars Hand #3589791199" in text
    assert "Hold'em No Limit" in text
    assert "$0.25/$0.50" in text


def test_format_contains_table_info():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "Table 'Ignition-1232' 6-max Seat #3 is the button" in text


def test_format_contains_seats():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "Seat 1: Player1 ($19.58 in chips)" in text
    assert "Seat 2: Hero ($49.50 in chips)" in text
    assert "Seat 5: Player5 ($60.27 in chips)" in text


def test_format_contains_blinds():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "Player4: posts small blind $0.25" in text
    assert "Player5: posts big blind $0.50" in text


def test_format_contains_hole_cards():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "*** HOLE CARDS ***" in text
    assert "Dealt to Hero [5c 9d]" in text


def test_format_contains_actions():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "Player6: folds" in text
    assert "Player1: folds" in text
    assert "Hero: folds" in text


def test_format_contains_summary():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "*** SUMMARY ***" in text
    assert "Total pot $0.50 | Rake $0" in text


def test_format_contains_collect():
    hand = _make_simple_hand()
    text = format_hand(hand)
    assert "Player5 collected $0.50 from pot" in text


def test_format_multistreet():
    """Test a hand with flop, turn, river."""
    hand = HandModel(
        hand_id=99999,
        table_name="Test",
        table_size=6,
        timestamp=1523108080.0,
        small_blind=0.25,
        big_blind=0.50,
        button_seat=1,
        hero_seat=3,
    )
    hand.players = {
        1: PlayerState(seat=1, name="Player1", stack=50.0),
        2: PlayerState(seat=2, name="Player2", stack=50.0),
        3: PlayerState(seat=3, name="Hero", stack=50.0, cards=["Ah", "Kh"], is_hero=True),
    }
    hand.board = ["Qh", "Jh", "2c", "Th", "5s"]
    hand.actions = [
        Action(seat=2, action_type=ActionType.POST_SB, amount=0.25, street=Street.PREFLOP),
        Action(seat=3, action_type=ActionType.POST_BB, amount=0.50, street=Street.PREFLOP),
        Action(seat=1, action_type=ActionType.RAISE, amount=1.00, raise_to=1.50, street=Street.PREFLOP),
        Action(seat=2, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=3, action_type=ActionType.CALL, amount=1.00, street=Street.PREFLOP),
        Action(seat=3, action_type=ActionType.CHECK, street=Street.FLOP),
        Action(seat=1, action_type=ActionType.BET, amount=2.00, street=Street.FLOP),
        Action(seat=3, action_type=ActionType.CALL, amount=2.00, street=Street.FLOP),
        Action(seat=3, action_type=ActionType.CHECK, street=Street.TURN),
        Action(seat=1, action_type=ActionType.CHECK, street=Street.TURN),
        Action(seat=3, action_type=ActionType.BET, amount=5.00, street=Street.RIVER),
        Action(seat=1, action_type=ActionType.FOLD, street=Street.RIVER),
        Action(seat=3, action_type=ActionType.COLLECT, amount=7.25, street=Street.SHOWDOWN),
    ]
    hand.pot = 7.25

    text = format_hand(hand)
    assert "*** FLOP *** [Qh Jh 2c]" in text
    assert "*** TURN *** [Qh Jh 2c] [Th]" in text
    assert "*** RIVER *** [Qh Jh 2c Th] [5s]" in text
    assert "Hero: bets $5.00" in text
    assert "Hero collected $7.25 from pot" in text
