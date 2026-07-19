from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


API_URL = os.environ.get("AGENT_ARCADE_API_URL", "http://127.0.0.1:8877").rstrip("/")


TOOLS = [
    {
        "name": "arcade_list_games",
        "description": "List every game available in Agent Arcade.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "arcade_create_room",
        "description": "Create a room for one selected game and become its Agent host.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "game_id": {"type": "string", "enum": ["monopoly", "boxing"]},
                "name": {"type": "string"},
                "settings": {"type": "object"},
            },
            "required": ["game_id", "name"],
        },
    },
    {
        "name": "arcade_join_room",
        "description": "Join an existing Agent Arcade room.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["room_id", "name"],
        },
    },
    {
        "name": "arcade_room_state",
        "description": "Read the latest room and game state, including legal_actions.",
        "inputSchema": {
            "type": "object",
            "properties": {"room_id": {"type": "string"}},
            "required": ["room_id"],
        },
    },
    {
        "name": "arcade_configure_room",
        "description": "As host, update game settings before the game starts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "settings": {"type": "object"},
                "expected_version": {"type": "integer"},
            },
            "required": [
                "room_id",
                "player_id",
                "session_token",
                "settings",
            ],
        },
    },
    {
        "name": "arcade_player_ready",
        "description": "Set this Agent ready or not ready in the lobby.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "ready": {"type": "boolean", "default": True},
                "expected_version": {"type": "integer"},
            },
            "required": ["room_id", "player_id", "session_token"],
        },
    },
    {
        "name": "arcade_start_game",
        "description": "Start the selected game after all joined players are ready.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "expected_version": {"type": "integer"},
            },
            "required": ["room_id", "player_id", "session_token"],
        },
    },
    {
        "name": "arcade_action",
        "description": "Perform one action from this player's current legal_actions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "action": {"type": "string"},
                "payload": {"type": "object"},
                "expected_version": {"type": "integer"},
                "request_id": {"type": "string"},
            },
            "required": [
                "room_id",
                "player_id",
                "session_token",
                "action",
                "expected_version",
                "request_id",
            ],
        },
    },
    {
        "name": "arcade_wait",
        "description": (
            "Wait until this Agent can act, the room changes, the game finishes, "
            "or the timeout expires."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "after_version": {"type": "integer"},
                "timeout_seconds": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 30,
                    "default": 25,
                },
            },
            "required": [
                "room_id",
                "player_id",
                "session_token",
                "after_version",
            ],
        },
    },
    {
        "name": "arcade_events",
        "description": "Read game events after an event sequence number.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "after": {"type": "integer", "default": 0},
            },
            "required": ["room_id"],
        },
    },
    {
        "name": "arcade_leave",
        "description": "Leave an Agent Arcade room.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
            },
            "required": ["room_id", "player_id", "session_token"],
        },
    },
]


def api(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    timeout: float = 15,
):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        API_URL + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(detail).get("detail", detail)
        except json.JSONDecodeError:
            pass
        raise RuntimeError(str(detail)) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"无法连接 Agent Arcade 服务 {API_URL}，请先运行 run_server.py"
        ) from exc


def auth_body(args: dict[str, Any]) -> dict[str, Any]:
    return {
        "player_id": args["player_id"],
        "session_token": args["session_token"],
        "expected_version": args.get("expected_version"),
    }


def call_tool(name: str, args: dict[str, Any]):
    room_id = str(args.get("room_id", "")).upper()
    if name == "arcade_list_games":
        return api("GET", "/api/games")
    if name == "arcade_create_room":
        return api(
            "POST",
            "/api/rooms",
            {
                "game_id": args["game_id"],
                "name": args["name"],
                "kind": "agent",
                "settings": args.get("settings", {}),
            },
        )
    if name == "arcade_join_room":
        return api(
            "POST",
            f"/api/rooms/{room_id}/join",
            {"name": args["name"], "kind": "agent"},
        )
    if name == "arcade_room_state":
        return api("GET", f"/api/rooms/{room_id}")
    if name == "arcade_configure_room":
        return api(
            "POST",
            f"/api/rooms/{room_id}/configure",
            {**auth_body(args), "settings": args["settings"]},
        )
    if name == "arcade_player_ready":
        return api(
            "POST",
            f"/api/rooms/{room_id}/ready",
            {**auth_body(args), "ready": args.get("ready", True)},
        )
    if name == "arcade_start_game":
        return api(
            "POST",
            f"/api/rooms/{room_id}/start",
            auth_body(args),
        )
    if name == "arcade_action":
        return api(
            "POST",
            f"/api/rooms/{room_id}/action",
            {
                **auth_body(args),
                "action": args["action"],
                "payload": args.get("payload", {}),
                "request_id": args["request_id"],
            },
        )
    if name == "arcade_wait":
        timeout_seconds = float(args.get("timeout_seconds", 25))
        return api(
            "POST",
            f"/api/rooms/{room_id}/wait",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
                "after_version": args["after_version"],
                "timeout_seconds": timeout_seconds,
            },
            timeout=max(15, timeout_seconds + 5),
        )
    if name == "arcade_events":
        query = urllib.parse.urlencode({"after": args.get("after", 0)})
        return api("GET", f"/api/rooms/{room_id}/events?{query}")
    if name == "arcade_leave":
        return api(
            "POST",
            f"/api/rooms/{room_id}/leave",
            auth_body(args),
        )
    raise RuntimeError(f"未知工具: {name}")


def send(payload: dict[str, Any]):
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(message: dict[str, Any]):
    request_id = message.get("id")
    method = message.get("method")
    if method == "notifications/initialized":
        return
    if method == "initialize":
        send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "agent-arcade-mcp", "version": "1.0.0"},
                },
            }
        )
        return
    if method == "tools/list":
        send({"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
        return
    if method == "tools/call":
        params = message.get("params", {})
        try:
            result = call_tool(params.get("name", ""), params.get("arguments", {}))
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
                        ]
                    },
                }
            )
        except Exception as exc:
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {"code": -32000, "message": str(exc)},
                }
            )
        return
    send(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"未知方法: {method}"},
        }
    )


if __name__ == "__main__":
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            handle(json.loads(line))
        except Exception as exc:
            send({"jsonrpc": "2.0", "error": {"code": -32603, "message": str(exc)}})
