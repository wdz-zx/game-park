import pytest
from fastapi.testclient import TestClient

from agent_arcade.mcp_server import TOOLS
from agent_arcade.server.app import app
from agent_arcade.server.room_manager import RoomError, RoomManager, manager


client = TestClient(app)


def setup_function():
    manager.rooms.clear()


def start_room(rooms: RoomManager, game_id: str = "boxing"):
    host = rooms.create_room(game_id, "房主", kind="human")
    guest = rooms.join_room(host["room_id"], "Agent", kind="agent")
    room_id = host["room_id"]
    rooms.set_ready(room_id, host["player_id"], host["session_token"], True)
    rooms.set_ready(room_id, guest["player_id"], guest["session_token"], True)
    started = rooms.start_game(
        room_id,
        host["player_id"],
        host["session_token"],
    )
    return host, guest, started


def test_catalog_health_and_web_entry():
    assert client.get("/api/health").json()["ok"]
    catalog = client.get("/api/games").json()["games"]
    assert {item["id"] for item in catalog} == {"monopoly", "boxing"}
    assert {item["name"] for item in catalog} == {"地产竞速", "四式拳台"}

    page = client.get("/")
    assert page.status_code == 200
    assert "Agent Arcade" in page.text
    assert "四式拳台" in page.text


def test_monopoly_uses_the_shared_room_and_action_flow():
    rooms = RoomManager()
    host, _, started = start_room(rooms, "monopoly")
    game_player = next(
        player
        for player in started["game"]["players"]
        if player["id"] == host["player_id"]
    )
    assert "roll" in {item["type"] for item in game_player["legal_actions"]}

    result = rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "roll",
        expected_version=started["version"],
        request_id="monopoly-roll-1",
    )

    assert result["game_id"] == "monopoly"
    assert result["action_feedback"]["actor_id"] == host["player_id"]
    assert result["version"] == started["version"] + 1


def test_stale_versions_are_rejected():
    rooms = RoomManager()
    host = rooms.create_room("boxing", "房主")
    stale_version = host["room"]["version"]
    rooms.join_room(host["room_id"], "Agent", kind="agent")

    with pytest.raises(RoomError, match="状态版本已更新"):
        rooms.set_ready(
            host["room_id"],
            host["player_id"],
            host["session_token"],
            True,
            expected_version=stale_version,
        )


def test_repeated_request_id_does_not_repeat_a_boxing_action():
    rooms = RoomManager()
    host, _, started = start_room(rooms)
    room = rooms.rooms[host["room_id"]]

    first = rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "jab",
        expected_version=started["version"],
        request_id="jab-1",
    )
    repeated = rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "uppercut",
        expected_version=started["version"],
        request_id="jab-1",
    )

    assert repeated == first
    assert room.version == first["version"]
    assert room.game.player_by_id(host["player_id"]).action.type == "jab"
    assert room.game.opponent_of(host["player_id"]).hp == 100


def test_a_second_button_press_is_rejected_while_action_is_active():
    rooms = RoomManager()
    host, _, started = start_room(rooms)
    first = rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "jab",
        expected_version=started["version"],
        request_id="jab-1",
    )

    with pytest.raises(RoomError, match="动作尚未结束"):
        rooms.action(
            host["room_id"],
            host["player_id"],
            host["session_token"],
            "uppercut",
            expected_version=first["version"],
            request_id="uppercut-too-soon",
        )


def test_boxing_accepts_both_players_actions_from_the_same_room_version():
    rooms = RoomManager()
    host, guest, started = start_room(rooms)
    room = rooms.rooms[host["room_id"]]

    class FakeClock:
        now = 300.0

        def __call__(self):
            return self.now

    clock = FakeClock()
    room.game.clock = clock
    room.game.started_at = clock.now

    rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "jab",
        expected_version=started["version"],
        request_id="simultaneous-jab",
    )
    rooms.action(
        host["room_id"],
        guest["player_id"],
        guest["session_token"],
        "guard",
        expected_version=started["version"],
        request_id="simultaneous-guard",
    )

    assert room.game.player_by_id(host["player_id"]).action.type == "jab"
    assert room.game.player_by_id(guest["player_id"]).action.type == "guard"

    clock.now += 1.0
    snapshot = rooms.snapshot(host["room_id"])
    guest_state = next(
        player
        for player in snapshot["game"]["players"]
        if player["id"] == guest["player_id"]
    )
    assert guest_state["hp"] == 97


def test_wait_reports_timeout_during_action_and_ready_after_completion():
    rooms = manager
    host, _, started = start_room(rooms)
    room = rooms.rooms[host["room_id"]]

    class FakeClock:
        now = 200.0

        def __call__(self):
            return self.now

    clock = FakeClock()
    room.game.clock = clock
    room.game.started_at = clock.now
    action_result = rooms.action(
        host["room_id"],
        host["player_id"],
        host["session_token"],
        "jab",
        expected_version=started["version"],
        request_id="wait-jab",
    )

    waiting = client.post(
        f"/api/rooms/{host['room_id']}/wait",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
            "after_version": action_result["version"],
            "timeout_seconds": 0,
        },
    ).json()
    assert waiting["reason"] == "timeout"
    assert waiting["timed_out"] is True

    clock.now += 0.8
    ready = client.post(
        f"/api/rooms/{host['room_id']}/wait",
        json={
            "player_id": host["player_id"],
            "session_token": host["session_token"],
            "after_version": action_result["version"],
            "timeout_seconds": 0,
        },
    ).json()
    assert ready["reason"] == "ready"
    assert ready["timed_out"] is False
    assert ready["room"]["game"]["players"][1]["hp"] == 88


def test_mcp_exposes_the_unified_tool_set():
    assert len(TOOLS) == 11
    assert {tool["name"] for tool in TOOLS} == {
        "arcade_list_games",
        "arcade_create_room",
        "arcade_join_room",
        "arcade_room_state",
        "arcade_configure_room",
        "arcade_player_ready",
        "arcade_start_game",
        "arcade_action",
        "arcade_wait",
        "arcade_events",
        "arcade_leave",
    }
