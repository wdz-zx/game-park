from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from math import ceil
from typing import Any, Callable

from .base import GameAdapter


ACTIONS = {
    "jab": {
        "label": "直拳",
        "duration": 0.8,
        "damage": 12,
        "description": "出手快，命中造成 12 点伤害。",
    },
    "uppercut": {
        "label": "上勾拳",
        "duration": 1.25,
        "damage": 20,
        "description": "出手较慢，命中造成 20 点伤害，防御不能抵消。",
    },
    "guard": {
        "label": "防御",
        "duration": 1.0,
        "damage": 0,
        "description": "抵挡直拳的大部分伤害。",
    },
    "dodge": {
        "label": "闪避",
        "duration": 0.7,
        "damage": 0,
        "description": "动作有效期间躲开直拳和上勾拳。",
    },
}


@dataclass
class ActiveAction:
    type: str
    started_at: float
    ends_at: float


@dataclass
class Fighter:
    id: str
    name: str
    kind: str
    avatar: str
    seat: int
    hp: int = 100
    action: ActiveAction | None = None


class BoxingRuleError(ValueError):
    pass


class BoxingGame:
    def __init__(
        self,
        players: list[dict[str, Any]],
        max_seconds: int = 90,
        clock: Callable[[], float] = time.time,
    ):
        if len(players) != 2:
            raise BoxingRuleError("拳击对战必须正好有两名玩家")
        self.clock = clock
        self.max_seconds = max_seconds
        self.started_at = self.clock()
        self.finished_at: float | None = None
        self.players = [
            Fighter(
                id=item["id"],
                name=item["name"],
                kind=item.get("kind", "human"),
                avatar=item.get("avatar", f"fighter-{index + 1}"),
                seat=item.get("seat", index),
            )
            for index, item in enumerate(players)
        ]
        self.events: list[dict[str, Any]] = []
        self.event_seq = 0
        self.result: dict[str, Any] | None = None
        self._emit("game_started", "拳击对战开始，双方各有 100 点血量")

    def _emit(self, event_type: str, message: str, **data: Any):
        self.event_seq += 1
        self.events.append(
            {
                "seq": self.event_seq,
                "type": event_type,
                "message": message,
                "at": self.clock(),
                **data,
            }
        )
        self.events = self.events[-200:]

    def player_by_id(self, player_id: str) -> Fighter:
        for player in self.players:
            if player.id == player_id:
                return player
        raise BoxingRuleError("玩家不存在")

    def opponent_of(self, player_id: str) -> Fighter:
        return next(player for player in self.players if player.id != player_id)

    def legal_actions(self, player_id: str) -> list[dict[str, Any]]:
        player = self.player_by_id(player_id)
        if self.result or player.hp <= 0 or player.action:
            return []
        return [
            {
                "type": action_id,
                "label": config["label"],
                "duration": config["duration"],
                "description": config["description"],
            }
            for action_id, config in ACTIONS.items()
        ]

    def perform(self, player_id: str, action: str, now: float | None = None):
        now = self.clock() if now is None else now
        self.advance(now)
        player = self.player_by_id(player_id)
        allowed = {item["type"] for item in self.legal_actions(player_id)}
        if action not in ACTIONS:
            raise BoxingRuleError("未知动作")
        if action not in allowed:
            if player.action:
                raise BoxingRuleError("当前动作尚未结束，不能执行下一个动作")
            raise BoxingRuleError("当前不能执行这个动作")
        duration = float(ACTIONS[action]["duration"])
        player.action = ActiveAction(action, now, now + duration)
        self._emit(
            "action_started",
            f"{player.name}使出{ACTIONS[action]['label']}",
            player_id=player.id,
            action=action,
            action_ends_at=player.action.ends_at,
        )

    @staticmethod
    def _active_at(action: ActiveAction | None, at: float) -> bool:
        return bool(action and action.started_at <= at <= action.ends_at)

    def _resolve_attack(self, attacker: Fighter, action: ActiveAction):
        target = self.opponent_of(attacker.id)
        action_name = ACTIONS[action.type]["label"]
        target_action = target.action if self._active_at(target.action, action.ends_at) else None
        if target_action and target_action.type == "dodge":
            self._emit(
                "attack_dodged",
                f"{target.name}闪开了{attacker.name}的{action_name}",
                attacker_id=attacker.id,
                target_id=target.id,
                action=action.type,
            )
            return

        damage = int(ACTIONS[action.type]["damage"])
        guarded = target_action and target_action.type == "guard"
        if guarded and action.type == "jab":
            damage = 3
            message = f"{target.name}挡住直拳，只受到 {damage} 点伤害"
        elif guarded and action.type == "uppercut":
            message = f"{attacker.name}的上勾拳突破防御，造成 {damage} 点伤害"
        else:
            message = f"{attacker.name}的{action_name}命中，造成 {damage} 点伤害"
        target.hp = max(0, target.hp - damage)
        self._emit(
            "attack_hit",
            message,
            attacker_id=attacker.id,
            target_id=target.id,
            action=action.type,
            damage=damage,
            target_hp=target.hp,
        )

    def _finish(self, reason: str):
        if self.result:
            return
        ordered = sorted(self.players, key=lambda item: item.hp, reverse=True)
        if ordered[0].hp == ordered[1].hp:
            winner_id = None
            message = "对战以平局结束"
        else:
            winner_id = ordered[0].id
            message = f"{ordered[0].name}获胜"
        self.finished_at = self.clock()
        self.result = {
            "reason": reason,
            "winner_id": winner_id,
            "rankings": [
                {"player_id": item.id, "name": item.name, "hp": item.hp}
                for item in ordered
            ],
        }
        self._emit("game_finished", message, reason=reason, winner_id=winner_id)

    def advance(self, now: float | None = None) -> bool:
        now = self.clock() if now is None else now
        if self.result:
            return False
        before_seq = self.event_seq
        due = [
            (player.action.ends_at, player, player.action)
            for player in self.players
            if player.action and player.action.ends_at <= now
        ]
        for _, player, action in sorted(due, key=lambda item: item[0]):
            if action.type in {"jab", "uppercut"}:
                self._resolve_attack(player, action)
        for _, player, action in due:
            if player.action is action:
                player.action = None
                self._emit(
                    "action_finished",
                    f"{player.name}的{ACTIONS[action.type]['label']}动作结束",
                    player_id=player.id,
                    action=action.type,
                )
        if any(player.hp <= 0 for player in self.players):
            self._finish("knockout")
        elif now - self.started_at >= self.max_seconds:
            self._finish("time_limit")
        return self.event_seq != before_seq

    def events_since(self, after_seq: int = 0) -> list[dict[str, Any]]:
        return [event for event in self.events if event["seq"] > after_seq]

    def snapshot(self, now: float | None = None) -> dict[str, Any]:
        now = self.clock() if now is None else now
        seconds_remaining = max(0, ceil(self.max_seconds - (now - self.started_at)))
        return {
            "goal": "用直拳、上勾拳、防御和闪避将对手血量降到 0",
            "phase": "FINISHED" if self.result else "FIGHTING",
            "started_at": self.started_at,
            "max_seconds": self.max_seconds,
            "seconds_remaining": seconds_remaining,
            "players": [
                {
                    **{
                        key: value
                        for key, value in asdict(player).items()
                        if key != "action"
                    },
                    "current_action": (
                        {
                            "type": player.action.type,
                            "label": ACTIONS[player.action.type]["label"],
                            "started_at": player.action.started_at,
                            "ends_at": player.action.ends_at,
                            "remaining_seconds": max(0, player.action.ends_at - now),
                        }
                        if player.action
                        else None
                    ),
                    "legal_actions": self.legal_actions(player.id),
                }
                for player in self.players
            ],
            "result": self.result,
            "event_seq": self.event_seq,
            "recent_events": self.events[-24:],
        }


class BoxingAdapter(GameAdapter):
    id = "boxing"
    name = "四式拳台"
    description = "在动作锁定规则下使用直拳、上勾拳、防御和闪避击败对手。"
    min_players = 2
    max_players = 2
    default_settings = {"duration": "standard"}
    strict_action_version = False

    def settings_schema(self) -> list[dict[str, Any]]:
        return [
            {
                "key": "duration",
                "label": "时长",
                "options": [
                    {"id": "quick", "name": "快速 45 秒"},
                    {"id": "standard", "name": "标准 90 秒"},
                ],
            }
        ]

    def normalize_settings(self, settings: dict[str, Any] | None) -> dict[str, Any]:
        merged = super().normalize_settings(settings)
        duration = str(merged.get("duration", "standard"))
        if duration not in {"quick", "standard"}:
            raise ValueError("未知拳击对战时长")
        return {"duration": duration}

    def create(
        self,
        players: list[dict[str, Any]],
        settings: dict[str, Any],
    ) -> BoxingGame:
        max_seconds = 45 if settings["duration"] == "quick" else 90
        return BoxingGame(players, max_seconds=max_seconds)

    def advance(self, game: BoxingGame) -> bool:
        return game.advance()

    def snapshot(self, game: BoxingGame) -> dict[str, Any]:
        return game.snapshot()

    def perform(
        self,
        game: BoxingGame,
        player_id: str,
        action: str,
        payload: dict[str, Any],
    ):
        try:
            return game.perform(player_id, action)
        except BoxingRuleError as exc:
            raise ValueError(str(exc)) from exc

    def events_since(self, game: BoxingGame, after_seq: int) -> list[dict[str, Any]]:
        return game.events_since(after_seq)

    def event_seq(self, game: BoxingGame) -> int:
        return game.event_seq

    def result(self, game: BoxingGame) -> dict[str, Any] | None:
        return game.result


adapter = BoxingAdapter()
