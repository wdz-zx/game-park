from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class GameAdapter(ABC):
    id: str
    name: str
    description: str
    min_players: int
    max_players: int
    default_settings: dict[str, Any]
    strict_action_version: bool = True

    def metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "min_players": self.min_players,
            "max_players": self.max_players,
            "default_settings": dict(self.default_settings),
            "settings": self.settings_schema(),
        }

    def settings_schema(self) -> list[dict[str, Any]]:
        return []

    def normalize_settings(self, settings: dict[str, Any] | None) -> dict[str, Any]:
        return {**self.default_settings, **(settings or {})}

    @abstractmethod
    def create(self, players: list[dict[str, Any]], settings: dict[str, Any]):
        raise NotImplementedError

    @abstractmethod
    def advance(self, game: Any) -> bool:
        raise NotImplementedError

    @abstractmethod
    def snapshot(self, game: Any) -> dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def perform(
        self,
        game: Any,
        player_id: str,
        action: str,
        payload: dict[str, Any],
    ):
        raise NotImplementedError

    @abstractmethod
    def events_since(self, game: Any, after_seq: int) -> list[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def event_seq(self, game: Any) -> int:
        raise NotImplementedError

    @abstractmethod
    def result(self, game: Any) -> dict[str, Any] | None:
        raise NotImplementedError
