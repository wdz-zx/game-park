from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


API_URL = os.environ.get("MONOPOLY_API_URL", "http://127.0.0.1:8765").rstrip("/")


TOOLS = [
    {
        "name": "room_create",
        "description": "Create a Monopoly room and become its host.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Agent display name"},
                "avatar": {"type": "string", "description": "Optional avatar id"},
                "mode": {
                    "type": "string",
                    "enum": ["classic", "quick", "classroom"],
                    "default": "classic",
                },
                "map_id": {
                    "type": "string",
                    "enum": ["classic", "classroom"],
                    "default": "classic",
                },
            },
            "required": ["name"],
        },
    },
    {
        "name": "room_join",
        "description": "Join an existing lobby. The game does not need a player count in advance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "name": {"type": "string"},
                "avatar": {"type": "string"},
            },
            "required": ["room_id", "name"],
        },
    },
    {
        "name": "room_state",
        "description": "Read lobby and game state, including legal actions.",
        "inputSchema": {
            "type": "object",
            "properties": {"room_id": {"type": "string"}},
            "required": ["room_id"],
        },
    },
    {
        "name": "room_configure",
        "description": "As the host, choose the lobby map and rule mode before the game starts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "map_id": {
                    "type": "string",
                    "enum": ["classic", "classroom"],
                },
                "mode": {
                    "type": "string",
                    "enum": ["classic", "quick", "classroom"],
                },
                "expected_version": {"type": "integer"},
            },
            "required": ["room_id", "player_id", "session_token"],
        },
    },
    {
        "name": "player_ready",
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
        "name": "game_start",
        "description": "Start the game. Only the host can call this after every joined player is ready.",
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
        "name": "game_action",
        "description": "Perform one legal game action for this Agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "action": {
                    "type": "string",
                    "enum": [
                        "roll",
                        "buy",
                        "pass",
                        "auction_bid",
                        "auction_pass",
                        "build",
                        "sell_house",
                        "mortgage",
                        "unmortgage",
                        "pay_bail",
                        "use_jail_card",
                        "declare_bankruptcy",
                    ],
                },
                "payload": {"type": "object"},
                "expected_version": {"type": "integer"},
                "request_id": {"type": "string"},
            },
            "required": ["room_id", "player_id", "session_token", "action"],
        },
    },
    {
        "name": "game_wait_for_turn",
        "description": (
            "Long-poll until this Agent can act, the room changes outside a game, "
            "the game finishes, or the timeout expires."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "room_id": {"type": "string"},
                "player_id": {"type": "string"},
                "session_token": {"type": "string"},
                "after_version": {
                    "type": "integer",
                    "description": "Version returned by the latest room_state call.",
                },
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
        "name": "game_events",
        "description": "Read game events after a sequence number.",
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
        "name": "player_leave",
        "description": "Leave a lobby or mark the player disconnected during a game.",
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
        raise RuntimeError(f"无法连接房间服务 {API_URL}，请先运行 run_server.py") from exc


def call_tool(name: str, args: dict[str, Any]):
    room_id = str(args.get("room_id", "")).upper()
    if name == "room_create":
        return api(
            "POST",
            "/api/rooms",
            {
                "name": args["name"],
                "kind": "agent",
                "avatar": args.get("avatar"),
                "mode": args.get("mode", "classic"),
                "map_id": args.get("map_id", "classic"),
            },
        )
    if name == "room_join":
        return api(
            "POST",
            f"/api/rooms/{room_id}/join",
            {"name": args["name"], "kind": "agent", "avatar": args.get("avatar")},
        )
    if name == "room_state":
        return api("GET", f"/api/rooms/{room_id}")
    if name == "room_configure":
        return api(
            "POST",
            f"/api/rooms/{room_id}/configure",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
                "mode": args.get("mode"),
                "map_id": args.get("map_id"),
                "expected_version": args.get("expected_version"),
            },
        )
    if name == "player_ready":
        return api(
            "POST",
            f"/api/rooms/{room_id}/ready",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
                "ready": args.get("ready", True),
                "expected_version": args.get("expected_version"),
            },
        )
    if name == "game_start":
        return api(
            "POST",
            f"/api/rooms/{room_id}/start",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
                "expected_version": args.get("expected_version"),
            },
        )
    if name == "game_action":
        return api(
            "POST",
            f"/api/rooms/{room_id}/action",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
                "action": args["action"],
                "payload": args.get("payload", {}),
                "expected_version": args.get("expected_version"),
                "request_id": args.get("request_id"),
            },
        )
    if name == "game_wait_for_turn":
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
    if name == "game_events":
        query = urllib.parse.urlencode({"after": args.get("after", 0)})
        return api("GET", f"/api/rooms/{room_id}/events?{query}")
    if name == "player_leave":
        return api(
            "POST",
            f"/api/rooms/{room_id}/leave",
            {
                "player_id": args["player_id"],
                "session_token": args["session_token"],
            },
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
                    "serverInfo": {"name": "monopoly-v2-mcp", "version": "2.0.0"},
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
