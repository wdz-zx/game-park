from server.game_engine import Game, SPACE_INDEX


def players():
    return [
        {"id": "p1", "name": "甲", "kind": "human", "avatar": "driver-red", "seat": 0},
        {"id": "p2", "name": "乙", "kind": "agent", "avatar": "driver-blue", "seat": 1},
    ]


class FixedDice:
    def __init__(self, values):
        self.values = iter(values)

    def randint(self, _minimum, _maximum):
        return next(self.values)


def test_monopoly_doubles_unbuilt_base_rent():
    game = Game(players(), seed=1)
    owner = game.player_by_id("p1")
    for property_id in ("mediterranean", "baltic"):
        game.properties[property_id].owner_id = owner.id
        owner.properties.append(property_id)
    assert game.owns_color("p1", "brown")
    assert game.calculate_rent("mediterranean") == 4


def test_building_is_explicit_and_even():
    game = Game(players(), seed=1)
    owner = game.player_by_id("p1")
    for property_id in ("mediterranean", "baltic"):
        game.properties[property_id].owner_id = owner.id
        owner.properties.append(property_id)
    before = owner.money
    game.perform("p1", "build", property_id="mediterranean")
    assert game.properties["mediterranean"].houses == 1
    assert owner.money == before - 50
    legal = game.legal_actions("p1")
    build_ids = {item.get("property_id") for item in legal if item["type"] == "build"}
    assert "mediterranean" not in build_ids
    assert "baltic" in build_ids


def test_card_move_resolves_destination():
    game = Game(players(), seed=1)
    game.current_player.pos = 7
    game.chance = [("move", {"pos": 24, "collect_go": True}, "前进到伊利诺伊大道")]
    game._resolve_landing(game.current_player)
    assert game.current_player.pos == SPACE_INDEX["illinois"]
    assert game.phase == "PURCHASE"
    assert game.pending["property_id"] == "illinois"


def test_roll_emits_dice_and_stepwise_move_events():
    game = Game(players(), seed=1)
    game.rng = FixedDice([2, 3])

    game.perform("p1", "roll")

    roll = next(event for event in game.events if event["type"] == "roll")
    move = next(event for event in game.events if event["type"] == "move")
    assert roll["dice"] == [2, 3]
    assert roll["total"] == 5
    assert move["player_id"] == "p1"
    assert move["from_pos"] == 0
    assert move["to_pos"] == 5
    assert move["steps"] == 5
    assert move["direct"] is False


def test_direct_move_event_contains_animation_endpoints():
    game = Game(players(), seed=1)
    player = game.current_player
    player.pos = 7

    game._send_to_jail(player, "测试")

    move = next(event for event in game.events if event["type"] == "move")
    assert move["player_id"] == "p1"
    assert move["from_pos"] == 7
    assert move["to_pos"] == SPACE_INDEX["jail"]
    assert move["steps"] is None
    assert move["direct"] is True


def test_round_limit_uses_net_worth_result():
    game = Game(players(), seed=1)
    game.round = game.max_rounds + 1
    game._check_limits()
    assert game.result["reason"] == "round_limit"
    assert game.phase == "FINISHED"


def test_negative_cash_enters_debt_before_bankruptcy():
    game = Game(players(), seed=1)
    player = game.current_player
    player.money = 10
    game._charge(player, 100, None, "测试费用")
    assert game.phase == "DEBT"
    assert not player.bankrupt
    assert "declare_bankruptcy" in {item["type"] for item in game.legal_actions(player.id)}


def test_declaring_bankruptcy_advances_to_next_player():
    game = Game(players(), seed=1)
    player = game.current_player
    player.money = -100
    game.phase = "DEBT"
    game.pending = {"type": "debt", "creditor_id": None}

    game.perform("p1", "declare_bankruptcy")

    assert player.bankrupt
    assert game.result["reason"] == "last_player"
    assert game.phase == "FINISHED"


def test_clearing_debt_with_mortgage_advances_turn():
    game = Game(players(), seed=1)
    player = game.current_player
    player.properties.append("boardwalk")
    game.properties["boardwalk"].owner_id = player.id
    player.money = -100
    game.phase = "DEBT"
    game.pending = {"type": "debt", "creditor_id": None}

    game.perform("p1", "mortgage", property_id="boardwalk")

    assert player.money == 100
    assert game.phase == "ROLL"
    assert game.current_player.id == "p2"


def test_auction_returns_to_original_roller_before_finishing_turn():
    game = Game(players(), seed=1)
    game.current_index = 1
    game.turn = 7
    game.phase = "PURCHASE"
    game.pending = {"type": "purchase", "property_id": "mediterranean"}

    game.perform("p2", "pass")
    game.perform("p1", "auction_bid", amount=10)
    game.perform("p2", "auction_pass")

    assert game.properties["mediterranean"].owner_id == "p1"
    assert game.current_player.id == "p1"
    assert game.turn == 8


def test_double_grants_extra_turn_and_three_doubles_send_player_to_jail():
    game = Game(players(), seed=1)
    game.rng = FixedDice([1, 1, 2, 2, 3, 3])

    game.perform("p1", "roll")
    if game.phase == "PURCHASE":
        game.perform("p1", "pass")
        while game.phase == "AUCTION":
            game.perform(game.current_player.id, "auction_pass")
    assert game.current_player.id == "p1"

    game.perform("p1", "roll")
    if game.phase == "PURCHASE":
        game.perform("p1", "pass")
        while game.phase == "AUCTION":
            game.perform(game.current_player.id, "auction_pass")
    assert game.current_player.id == "p1"

    game.perform("p1", "roll")
    assert game.player_by_id("p1").in_jail
    assert game.player_by_id("p1").pos == SPACE_INDEX["jail"]
    assert game.current_player.id == "p2"


def test_jail_releases_player_after_three_failed_rolls_and_charges_bail():
    game = Game(players(), seed=1)
    player = game.current_player
    game._send_to_jail(player, "测试")
    game.rng = FixedDice([1, 2, 1, 3, 2, 3])

    game.perform("p1", "roll")
    game.current_index = 0
    game.perform("p1", "roll")
    game.current_index = 0
    before = player.money
    game.perform("p1", "roll")

    assert not player.in_jail
    assert player.money == before - 50
    assert player.pos == (SPACE_INDEX["jail"] + 5) % 40


def test_jail_bail_debt_continues_movement_after_assets_are_liquidated():
    game = Game(players(), seed=1)
    player = game.current_player
    game._send_to_jail(player, "测试")
    player.jail_turns = 2
    player.money = 10
    player.properties.append("boardwalk")
    game.properties["boardwalk"].owner_id = player.id
    game.rng = FixedDice([2, 3])

    game.perform("p1", "roll")
    assert game.phase == "DEBT"
    game.perform("p1", "mortgage", property_id="boardwalk")

    assert not player.in_jail
    assert player.pos == SPACE_INDEX["penn_rr"]
    assert game.phase == "PURCHASE"


def test_classroom_map_uses_compact_board_and_its_own_color_groups():
    game = Game(players(), mode="classroom", map_id="classroom", seed=1)
    owner = game.player_by_id("p1")
    for property_id in ("breakfast_street", "maker_lane"):
        game.properties[property_id].owner_id = owner.id
        owner.properties.append(property_id)

    assert len(game.board) == 16
    assert game.map_id == "classroom"
    assert game.jail_index == 4
    assert game.owns_color("p1", "brown")
    assert game.calculate_rent("breakfast_street") == 28
    assert game.max_rounds == 6
    assert game.max_seconds == 180


def test_classroom_mode_finishes_after_six_rounds():
    game = Game(players(), mode="classroom", map_id="classroom", seed=1)
    game.round = 7

    game._check_limits()

    assert game.result["reason"] == "round_limit"
    assert game.snapshot()["remaining_rounds"] == 0
