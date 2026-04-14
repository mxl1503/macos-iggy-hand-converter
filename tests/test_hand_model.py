"""Tests for the hand data model."""

from iggy.hand.hand_model import (
    Action,
    ActionType,
    HandModel,
    PlayerState,
    Street,
)


def _make_hand() -> HandModel:
    hand = HandModel(
        hand_id=12345,
        table_name="Test-Table",
        table_size=6,
        timestamp=1523108080.0,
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
    return hand


def test_seated_players_sorted():
    hand = _make_hand()
    seated = hand.seated_players()
    seats = [p.seat for p in seated]
    assert seats == [1, 2, 3, 4, 5, 6]


def test_active_players():
    hand = _make_hand()
    hand.players[3].is_sitting_out = True
    active = hand.active_players()
    assert len(active) == 5
    assert all(not p.is_sitting_out for p in active)


def test_actions_for_street():
    hand = _make_hand()
    hand.actions = [
        Action(seat=4, action_type=ActionType.POST_SB, amount=0.25, street=Street.PREFLOP),
        Action(seat=5, action_type=ActionType.POST_BB, amount=0.50, street=Street.PREFLOP),
        Action(seat=6, action_type=ActionType.FOLD, street=Street.PREFLOP),
        Action(seat=1, action_type=ActionType.BET, amount=1.50, street=Street.FLOP),
    ]
    preflop = hand.actions_for_street(Street.PREFLOP)
    assert len(preflop) == 3
    flop = hand.actions_for_street(Street.FLOP)
    assert len(flop) == 1


def test_board_accessors():
    hand = _make_hand()
    hand.board = ["Ah", "Kd", "3s", "7c", "Ts"]
    assert hand.flop() == ["Ah", "Kd", "3s"]
    assert hand.turn() == "7c"
    assert hand.river() == "Ts"


def test_board_partial():
    hand = _make_hand()
    hand.board = ["Ah", "Kd"]
    assert hand.flop() == []
    assert hand.turn() is None
    assert hand.river() is None


def test_winners():
    hand = _make_hand()
    hand.actions = [
        Action(seat=5, action_type=ActionType.COLLECT, amount=1.50, street=Street.SHOWDOWN),
    ]
    w = hand.winners()
    assert len(w) == 1
    assert w[0] == (5, 1.50)


def test_total_pot_from_collect():
    hand = _make_hand()
    hand.actions = [
        Action(seat=5, action_type=ActionType.COLLECT, amount=2.50, street=Street.SHOWDOWN),
    ]
    assert hand.total_pot() == 2.50


def test_total_pot_from_pot_field():
    hand = _make_hand()
    hand.pot = 3.75
    assert hand.total_pot() == 3.75
