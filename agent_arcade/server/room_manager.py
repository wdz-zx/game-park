from __future__ import annotations

import copy
import secrets
import string
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Any

from agent_arcade.games import get_game, list_games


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
    game_id: str
    settings: dict[str, Any]
    state: str = "LOBBY"
    version: int = 1
    players: list[RoomPlayer] = field(default_factory=list)
    game: Any = None
    action_results: dict[tuple[str, str], dict[str, Any]] = field(
        default_factory=dict
    )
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
        adapter = get_game(room.game_id)
        occupied = {player.seat for player in room.players}
        seat = next(
            (index for index in range(adapter.max_players) if index not in occupied),
            -1,
        )
        if seat < 0:
            raise RoomError("房间已满")
        player_kind = kind if kind in {"human", "agent"} else "human"
        clean_name = (name or ("Agent" if player_kind == "agent" else "玩家")).strip()[:20]
        return RoomPlayer(
            id=secrets.token_urlsafe(8),
            token=secrets.token_urlsafe(24),
            name=clean_name,
            kind=player_kind,
            avatar=avatar if avatar in AVATARS else AVATARS[seat % len(AVATARS)],
            seat=seat,
            is_host=is_host,
        )

    def create_room(
        self,
        game_id: str,
        name: str,
        kind: str = "human",
        avatar: str | None = None,
        settings: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            try:
                adapter = get_game(game_id)
                normalized = adapter.normalize_settings(settings)
            except ValueError as exc:
                raise RoomError(str(exc)) from exc
            room = Room(
                id=self._room_code(),
                game_id=adapter.id,
                settings=normalized,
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
                raise RoomError("游戏已经开始，当前不支持中途加入")
            player = self._new_player(room, name, kind, avatar, False)
            room.players.append(player)
            self._bump(room)
            return self._identity_response(room, player)

    def configure_room(
        self,
        room_id: str,
        player_id: str,
        token: str,
        settings: dict[str, Any],
        expected_version: int | None = None,
    ) -> dict[str, Any]:
        with self.lock:
            room, player = self._authenticate(room_id, player_id, token)
            self._check_version(room, expected_version)
            if not player.is_host:
                raise RoomError("只有房主可以修改游戏设置")
            if room.state != "LOBBY":
                raise RoomError("游戏开始后不能修改设置")
            try:
                normalized = get_game(room.game_id).normalize_settings(
                    {**room.settings, **settings}
                )
            except ValueError as exc:
                raise RoomError(str(exc)) from exc
            if normalized != room.settings:
                room.settings = normalized
                for item in room.players:
                    item.ready = False
                self._bump(room)
            return self.snapshot(room.id)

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
            adapter = get_game(room.game_id)
            connected = [item for item in room.players if item.connected]
            if len(connected) < adapter.min_players:
                raise RoomError(f"至少需要 {adapter.min_players} 名在线玩家")
            if any(not item.ready for item in connected):
                raise RoomError("所有在线玩家都准备后才能开始")
            room.state = "STARTING"
            try:
                room.game = adapter.create(
                    [item.public() for item in connected],
                    room.settings,
                )
            except ValueError as exc:
                room.state = "LOBBY"
                raise RoomError(str(exc)) from exc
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
            self._refresh(room)
            adapter = get_game(room.game_id)
            if adapter.strict_action_version:
                self._check_version(room, expected_version)
            if room.state != "PLAYING" or room.game is None:
                raise RoomError("游戏尚未开始或已经结束")
            before_seq = adapter.event_seq(room.game)
            try:
                adapter.perform(room.game, player_id, action, payload or {})
            except ValueError as exc:
                raise RoomError(str(exc)) from exc
            if adapter.result(room.game):
                room.state = "FINISHED"
            self._bump(room)
            result = self.snapshot(room.id)
            feedback_events = adapter.events_since(room.game, before_seq)
            result["action_feedback"] = {
                "action": action,
                "actor_id": player_id,
                "summary": (
                    feedback_events[-1]["message"]
                    if feedback_events
                    else "动作已接受"
                ),
                "events": feedback_events,
                "state": room.state,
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
            self._refresh(room)
            adapter = get_game(room.game_id)
            return {
                "room_id": room.id,
                "version": room.version,
                "events": (
                    adapter.events_since(room.game, after_seq) if room.game else []
                ),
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
            self._refresh(room)
            adapter = get_game(room.game_id)
            connected = [player for player in room.players if player.connected]
            can_start = (
                room.state == "LOBBY"
                and len(connected) >= adapter.min_players
                and all(player.ready for player in connected)
            )
            game_snapshot = adapter.snapshot(room.game) if room.game else None
            return {
                "room_id": room.id,
                "game_id": room.game_id,
                "game_meta": adapter.metadata(),
                "settings": dict(room.settings),
                "state": room.state,
                "version": room.version,
                "capacity": adapter.max_players,
                "min_players": adapter.min_players,
                "can_start": can_start,
                "players": [
                    player.public()
                    for player in sorted(room.players, key=lambda item: item.seat)
                ],
                "game": game_snapshot,
            }

    def catalog(self) -> list[dict[str, Any]]:
        return list_games()

    def _identity_response(self, room: Room, player: RoomPlayer) -> dict[str, Any]:
        return {
            "room_id": room.id,
            "player_id": player.id,
            "session_token": player.token,
            "room": self.snapshot(room.id),
        }

    def _refresh(self, room: Room):
        if room.state != "PLAYING" or room.game is None:
            return
        adapter = get_game(room.game_id)
        changed = adapter.advance(room.game)
        if adapter.result(room.game):
            room.state = "FINISHED"
            changed = True
        if changed:
            self._bump(room)

    def _get(self, room_id: str) -> Room:
        room = self.rooms.get((room_id or "").upper())
        if not room:
            raise RoomError("房间不存在")
        return room

    def _authenticate(
        self,
        room_id: str,
        player_id: str,
        token: str,
    ) -> tuple[Room, RoomPlayer]:
        room = self._get(room_id)
        for player in room.players:
            if player.id == player_id and secrets.compare_digest(
                player.token, token or ""
            ):
                return room, player
        raise RoomError("玩家身份或会话令牌无效")

    @staticmethod
    def _check_version(room: Room, expected_version: int | None):
        if expected_version is not None and expected_version != room.version:
            raise RoomError(f"状态版本已更新，当前版本为 {room.version}")

    @staticmethod
    def _bump(room: Room):
        room.version += 1


manager = RoomManager()
