from __future__ import annotations

import copy
import secrets
import string
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from .game_engine import (
    MAP_DEFINITIONS,
    MODE_DEFINITIONS,
    Game,
    RuleError,
    available_maps,
    available_modes,
)


AVATARS = [
    "driver-red",
    "driver-green",
    "driver-yellow",
    "driver-blue",
    "driver-pink",
    "driver-orange",
]


@dataclass
class RoomPlayer:
    id: str
    token: str
    name: str
    kind: str
    avatar: str
    seat: int
    ready: bool = False
    connected: bool = True
    is_host: bool = False
    joined_at: float = field(default_factory=time.time)

    def public(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("token")
        return data


@dataclass
class Room:
    id: str
    mode: str
    map_id: str
    state: str = "LOBBY"
    version: int = 1
    players: list[RoomPlayer] = field(default_factory=list)
    game: Game | None = None
    action_results: dict[tuple[str, str], dict[str, Any]] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)


class RoomError(ValueError):
    pass


class RoomManager:
    def __init__(self):
        self.rooms: dict[str, Room] = {}
        self.lock = threading.RLock()

    def _room_code(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        while True:
            code = "".join(secrets.choice(alphabet) for _ in range(6))
            if code not in self.rooms:
                return code

    def _new_player(
        self,
        room: Room,
        name: str,
        kind: str,
        avatar: str | None,
        is_host: bool,
    ) -> RoomPlayer:
        occupied = {player.seat for player in room.players}
        seat = next((index for index in range(6) if index not in occupied), -1)
        if seat < 0:
            raise RoomError("房间已满")
        clean_name = (name or ("Agent" if kind == "agent" else "玩家")).strip()[:20]
        return RoomPlayer(
            id=secrets.token_urlsafe(8),
            token=secrets.token_urlsafe(24),
            name=clean_name,
            kind=kind if kind in {"human", "agent"} else "human",
            avatar=avatar if avatar in AVATARS else AVATARS[seat],
            seat=seat,
            is_host=is_host,
        )

    def create_room(
        self,
        name: str,
        kind: str = "human",
        avatar: str | None = None,
        mode: str = "classic",
        map_id: str = "classic",
    ) -> dict[str, Any]:
        with self.lock:
            room = Room(
                id=self._room_code(),
                mode=mode if mode in MODE_DEFINITIONS else "classic",
                map_id=map_id if map_id in MAP_DEFINITIONS else "classic",
            )
            host = self._new_player(room, name, kind, avatar, True)
            room.players.append(host)
            self.rooms[room.id] = room
            return self._identity_response(room, host)

    def join_room(
        self,
        room_id: str,
        name: str,
        kind: str = "agent",
        avatar: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room = self._get(room_id)
            if room.state != "LOBBY":
                raise RoomError("游戏已经开始，当前版本不支持中途加入")
            player = self._new_player(room, name, kind, avatar, False)
            room.players.append(player)
            self._bump(room)
            return self._identity_response(room, player)

    def configure_room(
        self,
        room_id: str,
        player_id: str,
        token: str,
        mode: str | None = None,
        map_id: str | None = None,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            self._check_version(room, expected_version)
            if not player.is_host:
                raise RoomError("只有房主可以修改地图和规则")
            if room.state != "LOBBY":
                raise RoomError("游戏开始后不能修改地图和规则")
            if mode is not None and mode not in MODE_DEFINITIONS:
                raise RoomError("未知游戏模式")
            if map_id is not None and map_id not in MAP_DEFINITIONS:
                raise RoomError("未知地图")
            changed = False
            if mode is not None and mode != room.mode:
                room.mode = mode
                changed = True
            if map_id is not None and map_id != room.map_id:
                room.map_id = map_id
                changed = True
            if changed:
                for item in room.players:
                    item.ready = False
                self._bump(room)
            return self.snapshot(room.id)

    def reconnect(self, room_id: str, player_id: str, token: str) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            player.connected = True
            self._bump(room)
            return self._identity_response(room, player)

    def set_ready(
        self,
        room_id: str,
        player_id: str,
        token: str,
        ready: bool,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            self._check_version(room, expected_version)
            if room.state != "LOBBY":
                raise RoomError("游戏开始后不能修改准备状态")
            player.ready = bool(ready)
            self._bump(room)
            return self.snapshot(room.id)

    def start_game(
        self,
        room_id: str,
        player_id: str,
        token: str,
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            self._check_version(room, expected_version)
            if not player.is_host:
                raise RoomError("只有房主可以开始游戏")
            if room.state != "LOBBY":
                raise RoomError("游戏已经开始")
            connected = [item for item in room.players if item.connected]
            if len(connected) < 2:
                raise RoomError("至少需要两名已连接玩家")
            if any(not item.ready for item in connected):
                raise RoomError("所有已加入玩家都准备后才能开始")
            room.state = "STARTING"
            room.game = Game(
                [item.public() for item in connected],
                mode=room.mode,
                map_id=room.map_id,
            )
            room.state = "PLAYING"
            self._bump(room)
            return self.snapshot(room.id)

    def action(
        self,
        room_id: str,
        player_id: str,
        token: str,
        action: str,
        payload: dict[str, Any] | None = None,
        expected_version: int | None = None,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room, _ = self._authenticate(room_id, player_id, token)
            request_key = (player_id, request_id) if request_id else None
            if request_key and request_key in room.action_results:
                return copy.deepcopy(room.action_results[request_key])
            self._check_version(room, expected_version)
            if room.state != "PLAYING" or not room.game:
                raise RoomError("游戏尚未开始")
            before_seq = room.game.event_seq
            try:
                room.game.perform(player_id, action, **(payload or {}))
            except RuleError as exc:
                raise RoomError(str(exc)) from exc
            if room.game.result:
                room.state = "FINISHED"
            self._bump(room)
            result = self.snapshot(room.id)
            feedback_events = room.game.events_since(before_seq)
            result["action_feedback"] = {
                "action": action,
                "actor_id": player_id,
                "summary": feedback_events[-1]["message"] if feedback_events else "动作已完成",
                "events": feedback_events,
                "next_player_id": result["game"]["current_player_id"],
                "phase": room.game.phase,
            }
            if request_key:
                room.action_results[request_key] = copy.deepcopy(result)
                if len(room.action_results) > 500:
                    oldest_key = next(iter(room.action_results))
                    room.action_results.pop(oldest_key)
            return result

    def leave(self, room_id: str, player_id: str, token: str) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            if room.state == "LOBBY":
                room.players.remove(player)
                if not room.players:
                    del self.rooms[room.id]
                    return {"deleted": True, "room_id": room.id}
                if player.is_host:
                    room.players[0].is_host = True
            else:
                player.connected = False
            self._bump(room)
            return self.snapshot(room.id)

    def events(self, room_id: str, after_seq: int = 0) -> dict[str, Any]:
        with self.lock:
            room = self._get(room_id)
            return {
                "room_id": room.id,
                "version": room.version,
                "events": room.game.events_since(after_seq) if room.game else [],
            }

    def authenticated_snapshot(
        self,
        room_id: str,
        player_id: str,
        token: str,
    ) -> dict[str, Any]:
        with self.lock:
            room, _ = self._authenticate(room_id, player_id, token)
            return self.snapshot(room.id)

    def snapshot(self, room_id: str) -> dict[str, Any]:
        with self.lock:
            room = self._get(room_id)
            game_snapshot = None
            if room.game:
                game_snapshot = room.game.snapshot()
                if room.state == "PLAYING" and room.game.result:
                    room.state = "FINISHED"
                    self._bump(room)
            connected = [player for player in room.players if player.connected]
            can_start = (
                room.state == "LOBBY"
                and len(connected) >= 2
                and all(player.ready for player in connected)
            )
            return {
                "room_id": room.id,
                "mode": room.mode,
                "map_id": room.map_id,
                "state": room.state,
                "version": room.version,
                "capacity": 6,
                "can_start": can_start,
                "available_maps": available_maps(),
                "available_modes": available_modes(),
                "players": [player.public() for player in sorted(room.players, key=lambda item: item.seat)],
                "game": game_snapshot,
            }

    def _identity_response(self, room: Room, player: RoomPlayer) -> dict[str, Any]:
        return {
            "room_id": room.id,
            "player_id": player.id,
            "session_token": player.token,
            "room": self.snapshot(room.id),
        }

    def _get(self, room_id: str) -> Room:
        room = self.rooms.get((room_id or "").upper())
        if not room:
            raise RoomError("房间不存在")
        return room

    def _authenticate(self, room_id: str, player_id: str, token: str) -> tuple[Room, RoomPlayer]:
        room = self._get(room_id)
        for player in room.players:
            if player.id == player_id and secrets.compare_digest(player.token, token or ""):
                return room, player
        raise RoomError("玩家身份或会话令牌无效")

    def _check_version(self, room: Room, expected_version: int | None):
        if expected_version is not None and expected_version != room.version:
            raise RoomError(f"状态版本已更新，当前版本为 {room.version}")

    @staticmethod
    def _bump(room: Room):
        room.version += 1


manager = RoomManager()
