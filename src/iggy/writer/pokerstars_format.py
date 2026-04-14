"""Serialize a HandModel into PokerStars-compatible hand history text.

The output follows the standard PokerStars text format that PokerTracker 4
can natively import.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from iggy.hand.hand_model import Action, ActionType, HandModel, Street

_CARD_DISPLAY = {
    "As": "As", "Ah": "Ah", "Ad": "Ad", "Ac": "Ac",
    "Ks": "Ks", "Kh": "Kh", "Kd": "Kd", "Kc": "Kc",
    "Qs": "Qs", "Qh": "Qh", "Qd": "Qd", "Qc": "Qc",
    "Js": "Js", "Jh": "Jh", "Jd": "Jd", "Jc": "Jc",
    "Ts": "Ts", "Th": "Th", "Td": "Td", "Tc": "Tc",
    "9s": "9s", "9h": "9h", "9d": "9d", "9c": "9c",
    "8s": "8s", "8h": "8h", "8d": "8d", "8c": "8c",
    "7s": "7s", "7h": "7h", "7d": "7d", "7c": "7c",
    "6s": "6s", "6h": "6h", "6d": "6d", "6c": "6c",
    "5s": "5s", "5h": "5h", "5d": "5d", "5c": "5c",
    "4s": "4s", "4h": "4h", "4d": "4d", "4c": "4c",
    "3s": "3s", "3h": "3h", "3d": "3d", "3c": "3c",
    "2s": "2s", "2h": "2h", "2d": "2d", "2c": "2c",
}


def _fmt_card(card: str) -> str:
    return _CARD_DISPLAY.get(card, card)


def _fmt_cards(cards: list[str]) -> str:
    return " ".join(_fmt_card(c) for c in cards)


def _fmt_amount(amount: float) -> str:
    if amount == int(amount):
        return f"${amount:.2f}"
    return f"${amount:.2f}"


def _table_size_label(num_seats: int) -> str:
    if num_seats <= 2:
        return "2-max"
    elif num_seats <= 6:
        return "6-max"
    else:
        return "9-max"


def format_hand(hand: HandModel) -> str:
    """Convert a HandModel into a PokerStars-format hand history string."""
    lines: list[str] = []
    dt = datetime.fromtimestamp(hand.timestamp, tz=timezone.utc)
    ts_str = dt.strftime("%Y/%m/%d %H:%M:%S") + " ET"

    lines.append(
        f"PokerStars Hand #{hand.hand_id}: Hold'em No Limit "
        f"({_fmt_amount(hand.small_blind)}/{_fmt_amount(hand.big_blind)}) - {ts_str}"
    )

    size_label = _table_size_label(hand.table_size)
    lines.append(
        f"Table '{hand.table_name}' {size_label} Seat #{hand.button_seat} is the button"
    )

    for player in hand.seated_players():
        lines.append(
            f"Seat {player.seat}: {player.name} ({_fmt_amount(player.stack)} in chips)"
        )

    sb_actions = [a for a in hand.actions if a.action_type == ActionType.POST_SB]
    bb_actions = [a for a in hand.actions if a.action_type == ActionType.POST_BB]

    for a in sb_actions:
        player = hand.players.get(a.seat)
        if player:
            lines.append(f"{player.name}: posts small blind {_fmt_amount(a.amount)}")

    for a in bb_actions:
        player = hand.players.get(a.seat)
        if player:
            lines.append(f"{player.name}: posts big blind {_fmt_amount(a.amount)}")

    lines.append("*** HOLE CARDS ***")
    hero = next((p for p in hand.players.values() if p.is_hero), None)
    if hero and hero.cards:
        lines.append(f"Dealt to {hero.name} [{_fmt_cards(hero.cards)}]")

    _append_street_actions(lines, hand, Street.PREFLOP)

    if hand.flop():
        lines.append(f"*** FLOP *** [{_fmt_cards(hand.flop())}]")
        _append_street_actions(lines, hand, Street.FLOP)

    if hand.turn():
        board_so_far = hand.board[:3]
        lines.append(
            f"*** TURN *** [{_fmt_cards(board_so_far)}] [{_fmt_card(hand.turn())}]"
        )
        _append_street_actions(lines, hand, Street.TURN)

    if hand.river():
        board_so_far = hand.board[:4]
        lines.append(
            f"*** RIVER *** [{_fmt_cards(board_so_far)}] [{_fmt_card(hand.river())}]"
        )
        _append_street_actions(lines, hand, Street.RIVER)

    showdown_actions = hand.actions_for_street(Street.SHOWDOWN)
    show_actions = [a for a in showdown_actions if a.action_type == ActionType.SHOW]
    if show_actions:
        lines.append("*** SHOW DOWN ***")
        for a in show_actions:
            player = hand.players.get(a.seat)
            if player and player.cards:
                lines.append(f"{player.name}: shows [{_fmt_cards(player.cards)}]")

    collect_actions = [a for a in hand.actions if a.action_type == ActionType.COLLECT]
    for a in collect_actions:
        player = hand.players.get(a.seat)
        if player:
            lines.append(f"{player.name} collected {_fmt_amount(a.amount)} from pot")

    uncalled = [a for a in hand.actions if a.action_type == ActionType.UNCALLED_BET]
    for a in uncalled:
        player = hand.players.get(a.seat)
        if player:
            lines.append(
                f"Uncalled bet ({_fmt_amount(a.amount)}) returned to {player.name}"
            )

    lines.append("*** SUMMARY ***")
    lines.append(f"Total pot {_fmt_amount(hand.total_pot())} | Rake $0")

    if hand.board:
        lines.append(f"Board [{_fmt_cards(hand.board)}]")

    for player in hand.seated_players():
        seat_desc = f"Seat {player.seat}: {player.name}"
        if player.seat == hand.button_seat:
            seat_desc += " (button)"

        sb_seat_nums = {a.seat for a in sb_actions}
        bb_seat_nums = {a.seat for a in bb_actions}
        if player.seat in sb_seat_nums:
            seat_desc += " (small blind)"
        elif player.seat in bb_seat_nums:
            seat_desc += " (big blind)"

        folded = any(
            a.seat == player.seat and a.action_type == ActionType.FOLD
            for a in hand.actions
        )
        won = any(
            a.seat == player.seat and a.action_type == ActionType.COLLECT
            for a in hand.actions
        )

        if folded:
            fold_action = next(
                a for a in hand.actions
                if a.seat == player.seat and a.action_type == ActionType.FOLD
            )
            street_name = fold_action.street.name.lower().replace("preflop", "before Flop")
            lines.append(f"{seat_desc} folded {street_name}")
        elif won:
            win_amount = sum(
                a.amount for a in hand.actions
                if a.seat == player.seat and a.action_type == ActionType.COLLECT
            )
            if player.cards:
                lines.append(
                    f"{seat_desc} showed [{_fmt_cards(player.cards)}] "
                    f"and won ({_fmt_amount(win_amount)})"
                )
            else:
                lines.append(
                    f"{seat_desc} collected ({_fmt_amount(win_amount)})"
                )
        else:
            if player.cards and not player.is_hero:
                lines.append(f"{seat_desc} mucked [{_fmt_cards(player.cards)}]")
            else:
                lines.append(f"{seat_desc} mucked")

    lines.append("")
    lines.append("")

    return "\n".join(lines)


def _append_street_actions(lines: list[str], hand: HandModel, street: Street) -> None:
    """Append formatted action lines for a given street, excluding blind posts."""
    for action in hand.actions_for_street(street):
        if action.action_type in (ActionType.POST_SB, ActionType.POST_BB):
            continue
        if action.action_type in (ActionType.COLLECT, ActionType.UNCALLED_BET):
            continue

        player = hand.players.get(action.seat)
        if not player:
            continue

        if action.action_type == ActionType.FOLD:
            lines.append(f"{player.name}: folds")
        elif action.action_type == ActionType.CHECK:
            lines.append(f"{player.name}: checks")
        elif action.action_type == ActionType.CALL:
            lines.append(f"{player.name}: calls {_fmt_amount(action.amount)}")
        elif action.action_type == ActionType.BET:
            lines.append(f"{player.name}: bets {_fmt_amount(action.amount)}")
        elif action.action_type == ActionType.RAISE:
            lines.append(
                f"{player.name}: raises {_fmt_amount(action.amount)} "
                f"to {_fmt_amount(action.raise_to)}"
            )
        elif action.action_type == ActionType.ALL_IN:
            lines.append(
                f"{player.name}: raises {_fmt_amount(action.amount)} "
                f"to {_fmt_amount(action.raise_to)} and is all-in"
            )
        elif action.action_type == ActionType.SHOW:
            if player.cards:
                lines.append(f"{player.name}: shows [{_fmt_cards(player.cards)}]")
        elif action.action_type == ActionType.MUCK:
            lines.append(f"{player.name}: mucks hand")
