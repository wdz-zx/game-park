from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .room_manager import RoomError, manager


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = ROOT.parent
WEB_ROOT = ROOT / "web"
MONOPOLY_ASSETS = WORKSPACE_ROOT / "monopoly_v2" / "web" / "assets"

app = FastAPI(title="Agent Arcade", version="1.0.0")
app.mount("/assets/monopoly", StaticFiles(directory=MONOPOLY_ASSETS), name="monopoly-assets")


class CreateRoomRequest(BaseModel):
    game_id: str
    name: str = Field(default="玩家", max_length=20)
    kind: str = "human"
    avatar: str | None = None
    settings: dict[str, Any] = Field(default_factory=dict)


class JoinRoomRequest(BaseModel):
    name: str = Field(default="玩家", max_length=20)
    kind: str = "human"
    avatar: str | None = None


class AuthRequest(BaseModel):
    player_id: str
    session_token: str
    expected_version: int | None = None


class ReadyRequest(AuthRequest):
    ready: bool = True


class ConfigureRequest(AuthRequest):
    settings: dict[str, Any] = Field(default_factory=dict)


class ActionRequest(AuthRequest):
    action: str
    payload: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = None


class WaitRequest(BaseModel):
    player_id: str
    session_token: str
    after_version: int = 0
    timeout_seconds: float = Field(default=25, ge=0, le=30)


class ConnectionHub:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = {}
        self.lock = asyncio.Lock()

    async def connect(self, room_id: str, websocket: WebSocket):
        await websocket.accept()
        async with self.lock:
            self.rooms.setdefault(room_id, set()).add(websocket)

    async def disconnect(self, room_id: str, websocket: WebSocket):
        async with self.lock:
            sockets = self.rooms.get(room_id)
            if sockets:
                sockets.discard(websocket)
                if not sockets:
                    self.rooms.pop(room_id, None)

    async def broadcast(self, room_id: str):
        try:
            payload = manager.snapshot(room_id)
        except RoomError:
            return
        async with self.lock:
            sockets = list(self.rooms.get(room_id, set()))
        stale = []
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:
                stale.append(websocket)
        for websocket in stale:
            await self.disconnect(room_id, websocket)


hub = ConnectionHub()


def room_error(exc: RoomError):
    raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/")
async def index():
    return FileResponse(WEB_ROOT / "index.html")


@app.get("/styles.css")
async def styles():
    return FileResponse(WEB_ROOT / "styles.css", media_type="text/css")


@app.get("/app.js")
async def script():
    return FileResponse(WEB_ROOT / "app.js", media_type="application/javascript")


@app.get("/api/health")
async def health():
    return {"ok": True, "service": "agent-arcade"}


@app.get("/api/games")
async def games():
    return {"games": manager.catalog()}


@app.post("/api/rooms")
async def create_room(body: CreateRoomRequest):
    try:
        result = manager.create_room(
            body.game_id,
            body.name,
            body.kind,
            body.avatar,
            body.settings,
        )
        await hub.broadcast(result["room_id"])
        return result
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/join")
async def join_room(room_id: str, body: JoinRoomRequest):
    try:
        result = manager.join_room(
            room_id,
            body.name,
            body.kind,
            body.avatar,
        )
        await hub.broadcast(result["room_id"])
        return result
    except RoomError as exc:
        room_error(exc)


@app.get("/api/rooms/{room_id}")
async def room_state(room_id: str):
    try:
        return manager.snapshot(room_id)
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/configure")
async def configure(room_id: str, body: ConfigureRequest):
    try:
        result = manager.configure_room(
            room_id,
            body.player_id,
            body.session_token,
            body.settings,
            body.expected_version,
        )
        await hub.broadcast(room_id.upper())
        return result
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/ready")
async def ready(room_id: str, body: ReadyRequest):
    try:
        result = manager.set_ready(
            room_id,
            body.player_id,
            body.session_token,
            body.ready,
            body.expected_version,
        )
        await hub.broadcast(room_id.upper())
        return result
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/start")
async def start(room_id: str, body: AuthRequest):
    try:
        result = manager.start_game(
            room_id,
            body.player_id,
            body.session_token,
            body.expected_version,
        )
        await hub.broadcast(room_id.upper())
        return result
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/action")
async def action(room_id: str, body: ActionRequest):
    try:
        result = manager.action(
            room_id,
            body.player_id,
            body.session_token,
            body.action,
            body.payload,
            body.expected_version,
            body.request_id,
        )
        await hub.broadcast(room_id.upper())
        return result
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/wait")
async def wait_until_ready(room_id: str, body: WaitRequest):
    deadline = asyncio.get_running_loop().time() + body.timeout_seconds
    while True:
        try:
            snapshot = manager.authenticated_snapshot(
                room_id,
                body.player_id,
                body.session_token,
            )
        except RoomError as exc:
            room_error(exc)
        game = snapshot.get("game") or {}
        game_player = next(
            (
                player
                for player in game.get("players", [])
                if player["id"] == body.player_id
            ),
            None,
        )
        legal_actions = game_player.get("legal_actions", []) if game_player else []
        if snapshot["state"] == "FINISHED":
            return {"timed_out": False, "reason": "finished", "room": snapshot}
        if snapshot["state"] == "PLAYING" and legal_actions:
            return {"timed_out": False, "reason": "ready", "room": snapshot}
        if snapshot["state"] != "PLAYING" and snapshot["version"] > body.after_version:
            return {"timed_out": False, "reason": "room_changed", "room": snapshot}
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            return {"timed_out": True, "reason": "timeout", "room": snapshot}
        await asyncio.sleep(min(0.1, remaining))


@app.get("/api/rooms/{room_id}/events")
async def events(room_id: str, after: int = 0):
    try:
        return manager.events(room_id, after)
    except RoomError as exc:
        room_error(exc)


@app.post("/api/rooms/{room_id}/leave")
async def leave(room_id: str, body: AuthRequest):
    try:
        result = manager.leave(
            room_id,
            body.player_id,
            body.session_token,
        )
        if not result.get("deleted"):
            await hub.broadcast(room_id.upper())
        return result
    except RoomError as exc:
        room_error(exc)


@app.websocket("/ws/rooms/{room_id}")
async def room_socket(websocket: WebSocket, room_id: str):
    room_id = room_id.upper()
    try:
        manager.snapshot(room_id)
    except RoomError:
        await websocket.close(code=4404)
        return
    await hub.connect(room_id, websocket)
    await websocket.send_json(manager.snapshot(room_id))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await hub.disconnect(room_id, websocket)
