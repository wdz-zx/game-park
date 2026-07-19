from __future__ import annotations

from typing import Any

from monopoly_v2.server.game_engine import (
    MAP_DEFINITIONS,
    MODE_DEFINITIONS,
    Game,
    RuleError,
    available_maps,
    available_modes,
)

from .base import GameAdapter


class MonopolyAdapter(GameAdapter):
    id = "monopoly"
    name = "地产竞速"
    description = "购买地产、组成同色组，在限制结束前取得最高净资产。"
    min_players = 2
    max_players = 6
    default_settings = {"map_id": "classroom", "mode": "classroom"}

    def settings_schema(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "map_id",
                "label": "地图",
                "options": available_maps(),
            },
            {
                "key": "mode",
                "label": "规则",
                "options": available_modes(),
            },
        ]

    def normalize_settings(self, settings: dict[str, Any] | None) -> dict[str, Any]:
        merged = super().normalize_settings(settings)
        map_id = str(merged.get("map_id", self.default_settings["map_id"]))
        mode = str(merged.get("mode", self.default_settings["mode"]))
        if map_id not in MAP_DEFINITIONS:
            raise ValueError("未知地产竞速地图")
        if mode not in MODE_DEFINITIONS:
            raise ValueError("未知地产竞速规则")
        return {"map_id": map_id, "mode": mode}

    def create(self, players: list[dict[str, Any]], settings: dict[str, Any]) -> Game:
        return Game(
            players,
            mode=settings["mode"],
            map_id=settings["map_id"],
        )

    def advance(self, game: Game) -> bool:
        before = (game.event_seq, game.result)
        game.snapshot()
        return before != (game.event_seq, game.result)

    def snapshot(self, game: Game) -> dict[str, Any]:
        return game.snapshot()

    def perform(
        self,
        game: Game,
        player_id: str,
        action: str,
        payload: dict[str, Any],
    ):
        try:
            return game.perform(player_id, action, **payload)
        except RuleError as exc:
            raise ValueError(str(exc)) from exc

    def events_since(self, game: Game, after_seq: int) -> list[dict[str, Any]]:
        return game.events_since(after_seq)

    def event_seq(self, game: Game) -> int:
        return game.event_seq

    def result(self, game: Game) -> dict[str, Any] | None:
        return game.result


adapter = MonopolyAdapter()
