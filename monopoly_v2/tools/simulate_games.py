from __future__ import annotations

import argparse
import random
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server.game_engine import Game


@dataclass
class SimulationResult:
    games: int
    reasons: dict[str, int]
    max_actions: int
    average_round: float
    max_round: int


def roster(count: int = 4) -> list[dict[str, object]]:
    return [
        {
            "id": f"player-{index}",
            "name": f"Agent-{index + 1}",
            "kind": "agent",
            "avatar": "driver-red",
            "seat": index,
        }
        for index in range(count)
    ]


def choose_action(game: Game, rng: random.Random) -> tuple[str, dict[str, object]]:
    player = game.current_player
    by_type: dict[str, list[dict[str, object]]] = {}
    for item in game.legal_actions(player.id):
        by_type.setdefault(str(item["type"]), []).append(item)

    if game.phase == "ROLL":
        builds = by_type.get("build", [])
        if builds and player.money > 500 and rng.random() < 0.45:
            item = rng.choice(builds)
            return "build", {"property_id": item["property_id"]}
        return "roll", {}

    if game.phase == "PURCHASE":
        buy = by_type.get("buy")
        if buy and player.money - int(buy[0]["price"]) >= 250:
            return "buy", {}
        return "pass", {}

    if game.phase == "AUCTION":
        bids = by_type.get("auction_bid")
        if bids:
            bid = bids[0]
            space = next(
                item
                for item in game.snapshot()["board"]
                if item["id"] == bid["property_id"]
            )
            ceiling = min(int(space["price"] * 1.1), max(0, player.money - 250))
            if int(bid["minimum"]) <= ceiling and rng.random() < 0.65:
                return "auction_bid", {"amount": bid["minimum"]}
        return "auction_pass", {}

    if game.phase == "DEBT":
        for action in ("sell_house", "mortgage", "declare_bankruptcy"):
            candidates = by_type.get(action)
            if candidates:
                item = candidates[0]
                payload = (
                    {"property_id": item["property_id"]}
                    if "property_id" in item
                    else {}
                )
                return action, payload

    raise RuntimeError(f"没有可执行策略: phase={game.phase}, actions={by_type}")


def simulate_games(
    count: int = 100,
    mode: str = "quick",
    map_id: str = "classic",
    player_count: int = 4,
    action_limit: int = 20_000,
) -> SimulationResult:
    reasons: Counter[str] = Counter()
    rounds: list[int] = []
    max_actions = 0

    for seed in range(count):
        strategy_rng = random.Random(seed * 17 + 3)
        game = Game(roster(player_count), mode=mode, map_id=map_id, seed=seed)
        actions = 0
        while not game.result and actions < action_limit:
            action, payload = choose_action(game, strategy_rng)
            game.perform(game.current_player.id, action, **payload)
            actions += 1
        if not game.result:
            raise RuntimeError(
                f"第 {seed} 局超过 {action_limit} 个动作仍未结束，当前阶段 {game.phase}"
            )
        reasons[game.result["reason"]] += 1
        rounds.append(game.round)
        max_actions = max(max_actions, actions)

    return SimulationResult(
        games=count,
        reasons=dict(reasons),
        max_actions=max_actions,
        average_round=round(sum(rounds) / len(rounds), 2),
        max_round=max(rounds),
    )


def main():
    parser = argparse.ArgumentParser(description="批量模拟 Monopoly V2 完整对局")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument(
        "--mode",
        choices=["classic", "quick", "classroom"],
        default="quick",
    )
    parser.add_argument(
        "--map",
        dest="map_id",
        choices=["classic", "classroom"],
        default="classic",
    )
    parser.add_argument("--players", type=int, choices=range(2, 7), default=4)
    args = parser.parse_args()
    print(simulate_games(args.games, args.mode, args.map_id, args.players))


if __name__ == "__main__":
    main()
