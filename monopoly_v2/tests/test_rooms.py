import pytest

from server.room_manager import RoomError, RoomManager


def test_agents_can_join_later_and_ready_before_start():
    rooms = RoomManager()
    host = rooms.create_room("房主", kind="human")
    room_id = host["room_id"]
    agent = rooms.join_room(room_id, "Agent-1", kind="agent")
    state = rooms.snapshot(room_id)
    assert len(state["players"]) == 2
    assert not state["can_start"]

    rooms.set_ready(room_id, host["player_id"], host["session_token"], True)
    state = rooms.set_ready(room_id, agent["player_id"], agent["session_token"], True)
    assert state["can_start"]

    started = rooms.start_game(room_id, host["player_id"], host["session_token"])
    assert started["state"] == "PLAYING"
    assert len(started["game"]["players"]) == 2


def test_start_requires_host_and_all_ready():
    rooms = RoomManager()
    host = rooms.create_room("房主")
    agent = rooms.join_room(host["room_id"], "Agent", kind="agent")
    with pytest.raises(RoomError):
        rooms.start_game(host["room_id"], agent["player_id"], agent["session_token"])


def test_stale_version_is_rejected():
    rooms = RoomManager()
    host = rooms.create_room("房主")
    old_version = host["room"]["version"]
    rooms.join_room(host["room_id"], "Agent", kind="agent")
    with pytest.raises(RoomError, match="状态版本已更新"):
        rooms.set_ready(
            host["room_id"],
            host["player_id"],
            host["session_token"],
            True,
            expected_version=old_version,
        )


def test_action_request_id_is_idempotent():
    rooms = RoomManager()
    host = rooms.create_room("房主")
    agent = rooms.join_room(host["room_id"], "Agent", kind="agent")
    room_id = host["room_id"]
    rooms.set_ready(room_id, host["player_id"], host["session_token"], True)
    rooms.set_ready(room_id, agent["player_id"], agent["session_token"], True)
    started = rooms.start_game(room_id, host["player_id"], host["session_token"])

    first = rooms.action(
        room_id,
        host["player_id"],
        host["session_token"],
        "roll",
        expected_version=started["version"],
        request_id="roll-1",
    )
    repeated = rooms.action(
        room_id,
        host["player_id"],
        host["session_token"],
        "roll",
        expected_version=started["version"],
        request_id="roll-1",
    )

    assert repeated == first
    assert rooms.snapshot(room_id)["version"] == first["version"]


def test_host_agent_can_switch_map_and_mode_before_start():
    rooms = RoomManager()
    host = rooms.create_room("房主 Agent", kind="agent")
    guest = rooms.join_room(host["room_id"], "试玩 Agent", kind="agent")
    room_id = host["room_id"]
    rooms.set_ready(room_id, host["player_id"], host["session_token"], True)
    rooms.set_ready(room_id, guest["player_id"], guest["session_token"], True)

    configured = rooms.configure_room(
        room_id,
        host["player_id"],
        host["session_token"],
        mode="classroom",
        map_id="classroom",
    )

    assert configured["mode"] == "classroom"
    assert configured["map_id"] == "classroom"
    assert not configured["can_start"]
    assert not any(player["ready"] for player in configured["players"])

    rooms.set_ready(room_id, host["player_id"], host["session_token"], True)
    rooms.set_ready(room_id, guest["player_id"], guest["session_token"], True)
    started = rooms.start_game(room_id, host["player_id"], host["session_token"])
    assert started["game"]["map_id"] == "classroom"
    assert started["game"]["mode"] == "classroom"
    assert len(started["game"]["board"]) == 16


def test_non_host_cannot_change_room_settings():
    rooms = RoomManager()
    host = rooms.create_room("房主")
    guest = rooms.join_room(host["room_id"], "Agent", kind="agent")

    with pytest.raises(RoomError, match="只有房主"):
        rooms.configure_room(
            host["room_id"],
            guest["player_id"],
            guest["session_token"],
            map_id="classroom",
        )
