from fastapi.testclient import TestClient

from mcp_server import TOOLS
from server.app import app
from server.room_manager import manager


client = TestClient(app)


def setup_function():
    manager.rooms.clear()


def test_health_and_web_entry_are_served():
    assert client.get("/api/health").json()["ok"]
    page = client.get("/")
    assert page.status_code == 200
    assert "地产竞速" in page.text


def test_http_room_flow_accepts_agent_after_host_creation():
    host = client.post(
        "/api/rooms",
        json={"name": "网页房主", "kind": "human", "mode": "quick"},
    ).json()
    room_id = host["room_id"]
    agent = client.post(
        f"/api/rooms/{room_id}/join",
        json={"name": "MCP Agent", "kind": "agent"},
    ).json()

    host_ready = client.post(
        f"/api/rooms/{room_id}/ready",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
            "ready": True,
        },
    )
    assert host_ready.status_code == 200
    agent_ready = client.post(
        f"/api/rooms/{room_id}/ready",
        json={
            "player_id": agent["player_id"],
            "session_token": agent["session_token"],
            "ready": True,
        },
    )
    assert agent_ready.json()["can_start"]

    started = client.post(
        f"/api/rooms/{room_id}/start",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
        },
    )
    assert started.status_code == 200
    assert started.json()["state"] == "PLAYING"
    assert len(started.json()["game"]["players"]) == 2


def test_http_host_can_configure_classroom_map():
    host = client.post(
        "/api/rooms",
        json={"name": "Agent 房主", "kind": "agent"},
    ).json()
    configured = client.post(
        f"/api/rooms/{host['room_id']}/configure",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
            "mode": "classroom",
            "map_id": "classroom",
            "expected_version": host["room"]["version"],
        },
    )

    assert configured.status_code == 200
    assert configured.json()["mode"] == "classroom"
    assert configured.json()["map_id"] == "classroom"
    assert {item["id"] for item in configured.json()["available_maps"]} == {
        "classic",
        "classroom",
    }


def test_wait_returns_immediately_for_current_player_and_times_out_for_other_player():
    host = client.post(
        "/api/rooms",
        json={"name": "房主", "kind": "human", "mode": "classroom", "map_id": "classroom"},
    ).json()
    guest = client.post(
        f"/api/rooms/{host['room_id']}/join",
        json={"name": "等待中的 Agent", "kind": "agent"},
    ).json()
    for identity in (host, guest):
        client.post(
            f"/api/rooms/{host['room_id']}/ready",
            json={
                "player_id": identity["player_id"],
                "session_token": identity["session_token"],
                "ready": True,
            },
        )
    started = client.post(
        f"/api/rooms/{host['room_id']}/start",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
        },
    ).json()

    current = client.post(
        f"/api/rooms/{host['room_id']}/wait",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
            "after_version": started["version"],
            "timeout_seconds": 0,
        },
    ).json()
    waiting = client.post(
        f"/api/rooms/{host['room_id']}/wait",
        json={
            "player_id": guest["player_id"],
            "session_token": guest["session_token"],
            "after_version": started["version"],
            "timeout_seconds": 0,
        },
    ).json()

    assert current["reason"] == "your_turn"
    assert current["timed_out"] is False
    assert waiting["reason"] == "timeout"
    assert waiting["timed_out"] is True


def test_mcp_exposes_wait_for_turn_as_tenth_tool():
    assert len(TOOLS) == 10
    assert "game_wait_for_turn" in {tool["name"] for tool in TOOLS}
