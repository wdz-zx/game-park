from __future__ import annotations

from .base import GameAdapter
from .boxing import adapter as boxing
from .monopoly import adapter as monopoly


GAME_REGISTRY: dict[str, GameAdapter] = {
    monopoly.id: monopoly,
    boxing.id: boxing,
}


def get_game(game_id: str) -> GameAdapter:
    try:
        return GAME_REGISTRY[game_id]
    except KeyError as exc:
        raise ValueError("游戏不存在") from exc


def list_games() -> list[dict]:
    return [adapter.metadata() for adapter in GAME_REGISTRY.values()]
