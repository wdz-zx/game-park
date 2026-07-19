import pytest

from agent_arcade.games.boxing import BoxingGame, BoxingRuleError


class FakeClock:
    def __init__(self, now: float = 100.0):
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float):
        self.now += seconds


def players():
    return [
        {
            "id": "p1",
            "name": "甲",
            "kind": "human",
            "avatar": "driver-red",
            "seat": 0,
        },
        {
            "id": "p2",
            "name": "乙",
            "kind": "agent",
            "avatar": "driver-blue",
            "seat": 1,
        },
    ]


def test_action_is_locked_until_its_animation_finishes():
    clock = FakeClock()
    game = BoxingGame(players(), clock=clock)

    game.perform("p1", "jab")

    assert game.legal_actions("p1") == []
    with pytest.raises(BoxingRuleError, match="动作尚未结束"):
        game.perform("p1", "uppercut")

    clock.advance(0.8)
    assert game.advance()
    assert game.player_by_id("p2").hp == 88
    assert {item["type"] for item in game.legal_actions("p1")} == {
        "jab",
        "uppercut",
        "guard",
        "dodge",
    }


def test_unknown_and_empty_actions_are_rejected_without_changing_health():
    clock = FakeClock()
    game = BoxingGame(players(), clock=clock)

    for action in ("", "乱点", "roll"):
        with pytest.raises(BoxingRuleError, match="未知动作"):
            game.perform("p1", action)

    assert [player.hp for player in game.players] == [100, 100]
    assert game.event_seq == 1


def test_both_players_can_act_at_the_same_time():
    clock = FakeClock()
    game = BoxingGame(players(), clock=clock)

    game.perform("p1", "jab")
    game.perform("p2", "jab")
    clock.advance(0.8)
    game.advance()

    assert [player.hp for player in game.players] == [88, 88]
    assert all(player.action is None for player in game.players)


def test_guard_reduces_jab_but_not_uppercut():
    clock = FakeClock()
    game = BoxingGame(players(), clock=clock)

    game.perform("p1", "jab")
    game.perform("p2", "guard")
    clock.advance(0.8)
    game.advance()
    assert game.player_by_id("p2").hp == 97

    clock.advance(0.2)
    game.advance()
    game.perform("p1", "uppercut")
    game.perform("p2", "guard")
    clock.advance(1.25)
    game.advance()
    assert game.player_by_id("p2").hp == 77


def test_dodge_only_works_while_it_is_active_at_impact():
    clock = FakeClock()
    game = BoxingGame(players(), clock=clock)

    game.perform("p1", "jab")
    clock.advance(0.2)
    game.perform("p2", "dodge")
    clock.advance(0.6)
    game.advance()

    assert game.player_by_id("p2").hp == 100
    assert any(event["type"] == "attack_dodged" for event in game.events)

