from tools.simulate_games import simulate_games


def test_quick_games_finish_within_action_limit():
    result = simulate_games(count=10, mode="quick", player_count=4, action_limit=2_000)
    assert result.games == 10
    assert sum(result.reasons.values()) == 10
    assert result.max_actions < 2_000


def test_classroom_games_finish_within_short_action_limit():
    result = simulate_games(
        count=20,
        mode="classroom",
        map_id="classroom",
        player_count=4,
        action_limit=300,
    )
    assert result.games == 20
    assert sum(result.reasons.values()) == 20
    assert result.max_round <= 7
    assert result.max_actions < 300
