from __future__ import annotations

import random
import time
from math import ceil
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Space:
    id: str
    name: str
    type: str
    price: int = 0
    base_rent: int = 0
    color: str = ""


CLASSIC_BOARD = [
    Space("go", "起点", "go"),
    Space("mediterranean", "地中海大道", "property", 60, 2, "brown"),
    Space("chest_1", "命运", "chest"),
    Space("baltic", "波罗的海大道", "property", 60, 4, "brown"),
    Space("income_tax", "所得税", "tax", base_rent=200),
    Space("reading_rr", "阅读铁路", "railroad", 200, 25),
    Space("oriental", "东方大道", "property", 100, 6, "lightblue"),
    Space("chance_1", "机会", "chance"),
    Space("vermont", "佛蒙特大道", "property", 100, 6, "lightblue"),
    Space("connecticut", "康涅狄格大道", "property", 120, 8, "lightblue"),
    Space("jail", "监狱 / 探访", "jail"),
    Space("st_charles", "圣查尔斯广场", "property", 140, 10, "pink"),
    Space("electric", "电力公司", "utility", 150),
    Space("states", "州大道", "property", 140, 10, "pink"),
    Space("virginia", "弗吉尼亚大道", "property", 160, 12, "pink"),
    Space("penn_rr", "宾夕法尼亚铁路", "railroad", 200, 25),
    Space("st_james", "圣詹姆斯广场", "property", 180, 14, "orange"),
    Space("chest_2", "命运", "chest"),
    Space("tennessee", "田纳西大道", "property", 180, 14, "orange"),
    Space("new_york", "纽约大道", "property", 200, 16, "orange"),
    Space("free_parking", "免费停车", "free_parking"),
    Space("kentucky", "肯塔基大道", "property", 220, 18, "red"),
    Space("chance_2", "机会", "chance"),
    Space("indiana", "印第安纳大道", "property", 220, 18, "red"),
    Space("illinois", "伊利诺伊大道", "property", 240, 20, "red"),
    Space("bo_rr", "B&O 铁路", "railroad", 200, 25),
    Space("atlantic", "大西洋大道", "property", 260, 22, "yellow"),
    Space("ventnor", "文特诺大道", "property", 260, 22, "yellow"),
    Space("water", "自来水公司", "utility", 150),
    Space("marvin", "马文花园", "property", 280, 24, "yellow"),
    Space("go_to_jail", "前往监狱", "go_to_jail"),
    Space("pacific", "太平洋大道", "property", 300, 26, "green"),
    Space("north_carolina", "北卡罗来纳大道", "property", 300, 26, "green"),
    Space("chest_3", "命运", "chest"),
    Space("pennsylvania", "宾夕法尼亚大道", "property", 320, 28, "green"),
    Space("short_rr", "短程铁路", "railroad", 200, 25),
    Space("chance_3", "机会", "chance"),
    Space("park_place", "公园广场", "property", 350, 35, "blue"),
    Space("luxury_tax", "奢侈品税", "tax", base_rent=100),
    Space("boardwalk", "百老汇", "property", 400, 50, "blue"),
]

CLASSROOM_BOARD = [
    Space("class_go", "集合点", "go"),
    Space("breakfast_street", "早餐街", "property", 100, 14, "brown"),
    Space("class_chance", "灵感卡", "chance"),
    Space("maker_lane", "创客巷", "property", 120, 18, "brown"),
    Space("class_jail", "留堂 / 探访", "jail"),
    Space("school_bus", "校车站", "railroad", 160, 30),
    Space("lab_road", "实验路", "property", 160, 24, "lightblue"),
    Space("robot_lane", "机器人巷", "property", 180, 28, "lightblue"),
    Space("class_free_parking", "课间休息", "free_parking"),
    Space("class_chest", "补给卡", "chest"),
    Space("sports_road", "运动场路", "property", 220, 34, "green"),
    Space("art_lane", "艺术长廊", "property", 240, 38, "green"),
    Space("class_go_to_jail", "前往留堂室", "go_to_jail"),
    Space("power_lab", "能源实验室", "utility", 180),
    Space("innovation_road", "创新大道", "property", 280, 46, "blue"),
    Space("future_plaza", "未来广场", "property", 320, 54, "blue"),
]

CLASSIC_COLOR_GROUPS = {
    "brown": ["mediterranean", "baltic"],
    "lightblue": ["oriental", "vermont", "connecticut"],
    "pink": ["st_charles", "states", "virginia"],
    "orange": ["st_james", "tennessee", "new_york"],
    "red": ["kentucky", "indiana", "illinois"],
    "yellow": ["atlantic", "ventnor", "marvin"],
    "green": ["pacific", "north_carolina", "pennsylvania"],
    "blue": ["park_place", "boardwalk"],
}

CLASSIC_HOUSE_COST = {
    "brown": 50,
    "lightblue": 50,
    "pink": 100,
    "orange": 100,
    "red": 150,
    "yellow": 150,
    "green": 200,
    "blue": 200,
}

CLASSIC_PROPERTY_RENTS = {
    "mediterranean": [2, 10, 30, 90, 160, 250],
    "baltic": [4, 20, 60, 180, 320, 450],
    "oriental": [6, 30, 90, 270, 400, 550],
    "vermont": [6, 30, 90, 270, 400, 550],
    "connecticut": [8, 40, 100, 300, 450, 600],
    "st_charles": [10, 50, 150, 450, 625, 750],
    "states": [10, 50, 150, 450, 625, 750],
    "virginia": [12, 60, 180, 500, 700, 900],
    "st_james": [14, 70, 200, 550, 750, 950],
    "tennessee": [14, 70, 200, 550, 750, 950],
    "new_york": [16, 80, 220, 600, 800, 1000],
    "kentucky": [18, 90, 250, 700, 875, 1050],
    "indiana": [18, 90, 250, 700, 875, 1050],
    "illinois": [20, 100, 300, 750, 925, 1100],
    "atlantic": [22, 110, 330, 800, 975, 1150],
    "ventnor": [22, 110, 330, 800, 975, 1150],
    "marvin": [24, 120, 360, 850, 1025, 1200],
    "pacific": [26, 130, 390, 900, 1100, 1275],
    "north_carolina": [26, 130, 390, 900, 1100, 1275],
    "pennsylvania": [28, 150, 450, 1000, 1200, 1400],
    "park_place": [35, 175, 500, 1100, 1300, 1500],
    "boardwalk": [50, 200, 600, 1400, 1700, 2000],
}

CLASSROOM_COLOR_GROUPS = {
    "brown": ["breakfast_street", "maker_lane"],
    "lightblue": ["lab_road", "robot_lane"],
    "green": ["sports_road", "art_lane"],
    "blue": ["innovation_road", "future_plaza"],
}

CLASSROOM_HOUSE_COST = {
    "brown": 60,
    "lightblue": 80,
    "green": 100,
    "blue": 120,
}

CLASSROOM_PROPERTY_RENTS = {
    "breakfast_street": [14, 60, 160, 420, 600, 800],
    "maker_lane": [18, 80, 200, 500, 700, 900],
    "lab_road": [24, 100, 260, 650, 850, 1050],
    "robot_lane": [28, 120, 300, 720, 950, 1150],
    "sports_road": [34, 140, 360, 820, 1050, 1300],
    "art_lane": [38, 160, 400, 900, 1150, 1400],
    "innovation_road": [46, 190, 480, 1050, 1350, 1650],
    "future_plaza": [54, 220, 560, 1200, 1500, 1850],
}

MAP_DEFINITIONS = {
    "classic": {
        "id": "classic",
        "name": "经典城市",
        "description": "40 格完整地产地图，适合标准与快速规则。",
        "spaces": CLASSIC_BOARD,
        "color_groups": CLASSIC_COLOR_GROUPS,
        "house_cost": CLASSIC_HOUSE_COST,
        "property_rents": CLASSIC_PROPERTY_RENTS,
        "jail_id": "jail",
    },
    "classroom": {
        "id": "classroom",
        "name": "课堂环线",
        "description": "16 格紧凑地图，减少等待并突出同色组竞争。",
        "spaces": CLASSROOM_BOARD,
        "color_groups": CLASSROOM_COLOR_GROUPS,
        "house_cost": CLASSROOM_HOUSE_COST,
        "property_rents": CLASSROOM_PROPERTY_RENTS,
        "jail_id": "class_jail",
    },
}

MODE_DEFINITIONS = {
    "classic": {
        "name": "经典",
        "starting_cash": 1500,
        "go_salary": 200,
        "max_rounds": 120,
        "max_seconds": 30 * 60,
        "stall_round_limit": 30,
    },
    "quick": {
        "name": "快速",
        "starting_cash": 1000,
        "go_salary": 100,
        "max_rounds": 60,
        "max_seconds": 15 * 60,
        "stall_round_limit": 18,
    },
    "classroom": {
        "name": "课堂极速",
        "starting_cash": 900,
        "go_salary": 150,
        "max_rounds": 6,
        "max_seconds": 3 * 60,
        "stall_round_limit": 3,
    },
}


def available_maps() -> list[dict[str, Any]]:
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "description": item["description"],
            "spaces": len(item["spaces"]),
        }
        for item in MAP_DEFINITIONS.values()
    ]


def available_modes() -> list[dict[str, Any]]:
    return [
        {
            "id": mode_id,
            "name": item["name"],
            "max_rounds": item["max_rounds"],
            "max_seconds": item["max_seconds"],
        }
        for mode_id, item in MODE_DEFINITIONS.items()
    ]


# Backwards-compatible aliases for callers that inspect the original board.
BOARD = CLASSIC_BOARD
SPACE_BY_ID = {space.id: space for space in BOARD}
SPACE_INDEX = {space.id: index for index, space in enumerate(BOARD)}
COLOR_GROUPS = CLASSIC_COLOR_GROUPS
HOUSE_COST = CLASSIC_HOUSE_COST
PROPERTY_RENTS = CLASSIC_PROPERTY_RENTS


@dataclass
class PropertyState:
    owner_id: str | None = None
    houses: int = 0
    mortgaged: bool = False


@dataclass
class PlayerState:
    id: str
    name: str
    kind: str
    avatar: str
    seat: int
    money: int
    pos: int = 0
    in_jail: bool = False
    jail_turns: int = 0
    jail_cards: int = 0
    bankrupt: bool = False
    properties: list[str] = field(default_factory=list)


class RuleError(ValueError):
    pass


class Game:
    def __init__(
        self,
        players: list[dict[str, Any]],
        mode: str = "classic",
        map_id: str = "classic",
        seed: int | None = None,
    ):
        if len(players) < 2:
            raise RuleError("至少需要两名玩家")
        self.mode = mode if mode in MODE_DEFINITIONS else "classic"
        self.map_id = map_id if map_id in MAP_DEFINITIONS else "classic"
        map_definition = MAP_DEFINITIONS[self.map_id]
        mode_definition = MODE_DEFINITIONS[self.mode]
        self.map_name = str(map_definition["name"])
        self.board = list(map_definition["spaces"])
        self.space_by_id = {space.id: space for space in self.board}
        self.space_index = {space.id: index for index, space in enumerate(self.board)}
        self.color_groups = {
            color: list(property_ids)
            for color, property_ids in map_definition["color_groups"].items()
        }
        self.house_cost = dict(map_definition["house_cost"])
        self.property_rents = {
            property_id: list(rents)
            for property_id, rents in map_definition["property_rents"].items()
        }
        self.jail_index = self.space_index[str(map_definition["jail_id"])]
        self.rng = random.Random(seed)
        self.starting_cash = int(mode_definition["starting_cash"])
        self.go_salary = int(mode_definition["go_salary"])
        self.max_rounds = int(mode_definition["max_rounds"])
        self.max_seconds = int(mode_definition["max_seconds"])
        self.stall_round_limit = int(mode_definition["stall_round_limit"])
        self.started_at = time.time()
        self.finished_at: float | None = None
        self.players = [
            PlayerState(
                id=item["id"],
                name=item["name"],
                kind=item.get("kind", "human"),
                avatar=item.get("avatar", "driver-red"),
                seat=item.get("seat", index),
                money=self.starting_cash,
            )
            for index, item in enumerate(players)
        ]
        self.properties = {
            space.id: PropertyState()
            for space in self.board
            if space.type in {"property", "railroad", "utility"}
        }
        self.current_index = 0
        self.turn = 0
        self.round = 1
        self.phase = "ROLL"
        self.pending: dict[str, Any] | None = None
        self.doubles_count = 0
        self.last_roll = [0, 0]
        self.last_roll_was_double = False
        self.events: list[dict[str, Any]] = []
        self.event_seq = 0
        self.last_meaningful_round = 1
        self.result: dict[str, Any] | None = None
        self.chance, self.chest = self._build_decks()
        self._emit(
            "game_started",
            f"{self.map_name}游戏开始，每人初始资金 ${self.starting_cash}",
            map_id=self.map_id,
            mode=self.mode,
        )

    @property
    def current_player(self) -> PlayerState:
        return self.players[self.current_index]

    def _shuffled(self, cards: list[tuple[str, dict[str, Any], str]]):
        cards = list(cards)
        self.rng.shuffle(cards)
        return cards

    def _build_decks(self):
        if self.map_id == "classroom":
            chance = [
                ("move", {"space_id": "class_go", "collect_go": True}, "回到集合点并领取补给"),
                ("move", {"space_id": "innovation_road", "collect_go": True}, "前进到创新大道"),
                ("move", {"space_id": "future_plaza", "collect_go": False}, "前进到未来广场"),
                ("move_relative", {"steps": -2}, "方案返工，后退两格"),
                ("jail", {}, "课堂纪律检查，直接前往留堂室"),
                ("money", {"amount": 120}, "项目展示奖励 +$120"),
                ("money", {"amount": -80}, "器材损坏赔偿 -$80"),
                ("jail_card", {}, "获得一张免留堂卡"),
            ]
            chest = [
                ("move", {"space_id": "class_go", "collect_go": True}, "回到集合点并领取补给"),
                ("money", {"amount": 150}, "小组协作奖励 +$150"),
                ("money", {"amount": 80}, "找到备用材料 +$80"),
                ("money", {"amount": -60}, "补交打印费用 -$60"),
                ("money", {"amount": -100}, "紧急采购 -$100"),
                ("jail_card", {}, "获得一张免留堂卡"),
            ]
        else:
            chance = [
                ("move", {"space_id": "go", "collect_go": True}, "前进到起点，领取工资"),
                ("move", {"space_id": "illinois", "collect_go": True}, "前进到伊利诺伊大道"),
                ("move", {"space_id": "st_charles", "collect_go": True}, "前进到圣查尔斯广场"),
                ("move", {"space_id": "boardwalk", "collect_go": False}, "前进到百老汇"),
                ("move_relative", {"steps": -3}, "后退三格"),
                ("jail", {}, "直接前往监狱"),
                ("money", {"amount": 150}, "银行红利 +$150"),
                ("money", {"amount": -100}, "交通罚款 -$100"),
                ("jail_card", {}, "获得一张出狱卡"),
                ("repairs", {"house": 25, "hotel": 100}, "按建筑数量支付维修费"),
            ]
            chest = [
                ("move", {"space_id": "go", "collect_go": True}, "回到起点，领取工资"),
                ("money", {"amount": 200}, "银行结算 +$200"),
                ("money", {"amount": 100}, "保险到期 +$100"),
                ("money", {"amount": 50}, "股票分红 +$50"),
                ("money", {"amount": -50}, "医生费用 -$50"),
                ("money", {"amount": -100}, "医院费用 -$100"),
                ("jail", {}, "直接前往监狱"),
                ("jail_card", {}, "获得一张出狱卡"),
            ]
        return self._shuffled(chance), self._shuffled(chest)

    def _emit(self, event_type: str, message: str, **data: Any):
        self.event_seq += 1
        event = {
            "seq": self.event_seq,
            "type": event_type,
            "message": message,
            "turn": self.turn,
            "round": self.round,
            "at": time.time(),
            **data,
        }
        self.events.append(event)
        self.events = self.events[-300:]

    def _require_turn(self, player_id: str):
        if self.result:
            raise RuleError("游戏已经结束")
        if self.current_player.id != player_id:
            raise RuleError("现在不是你的回合")

    def owns_color(self, player_id: str, color: str) -> bool:
        group = self.color_groups.get(color, [])
        return bool(group) and all(
            self.properties[property_id].owner_id == player_id for property_id in group
        )

    def calculate_rent(self, property_id: str, dice_total: int | None = None) -> int:
        space = self.space_by_id[property_id]
        state = self.properties[property_id]
        if state.owner_id is None or state.mortgaged:
            return 0
        owner = self.player_by_id(state.owner_id)
        if space.type == "railroad":
            count = sum(
                1
                for owned_id in owner.properties
                if self.space_by_id[owned_id].type == "railroad"
            )
            return space.base_rent * (2 ** max(0, count - 1))
        if space.type == "utility":
            count = sum(
                1
                for owned_id in owner.properties
                if self.space_by_id[owned_id].type == "utility"
            )
            return (dice_total or sum(self.last_roll) or 7) * (10 if count == 2 else 4)
        if state.houses:
            return self.property_rents[property_id][min(state.houses, 5)]
        multiplier = 2 if self.owns_color(owner.id, space.color) else 1
        return space.base_rent * multiplier

    def player_by_id(self, player_id: str) -> PlayerState:
        for player in self.players:
            if player.id == player_id:
                return player
        raise RuleError("玩家不存在")

    def legal_actions(self, player_id: str) -> list[dict[str, Any]]:
        if self.result or self.current_player.id != player_id:
            return []
        player = self.current_player
        if self.phase == "ROLL":
            actions: list[dict[str, Any]] = [{"type": "roll"}]
            if player.in_jail:
                if player.money >= 50:
                    actions.append({"type": "pay_bail", "amount": 50})
                if player.jail_cards:
                    actions.append({"type": "use_jail_card"})
            actions.extend(self._management_actions(player))
            return actions
        if self.phase == "PURCHASE":
            space = self.space_by_id[self.pending["property_id"]]
            actions = [{"type": "pass", "property_id": space.id}]
            if player.money >= space.price:
                actions.insert(0, {"type": "buy", "property_id": space.id, "price": space.price})
            return actions
        if self.phase == "AUCTION":
            auction = self.pending
            if auction["bidder_id"] != player_id:
                return []
            minimum = max(10, auction["current_bid"] + 10)
            actions = [{"type": "auction_pass", "property_id": auction["property_id"]}]
            if player.money >= minimum:
                actions.insert(
                    0,
                    {
                        "type": "auction_bid",
                        "property_id": auction["property_id"],
                        "minimum": minimum,
                    },
                )
            return actions
        if self.phase == "DEBT":
            actions = self._management_actions(player)
            actions.append({"type": "declare_bankruptcy"})
            return actions
        return []

    def _management_actions(self, player: PlayerState) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        for property_id in player.properties:
            state = self.properties[property_id]
            space = self.space_by_id[property_id]
            if state.houses > 0 and self._can_sell_house(property_id):
                actions.append(
                    {
                        "type": "sell_house",
                        "property_id": property_id,
                        "amount": self.house_cost[space.color] // 2,
                    }
                )
            if (
                not state.mortgaged
                and state.houses == 0
                and self._color_has_no_buildings(space.color)
            ):
                actions.append(
                    {
                        "type": "mortgage",
                        "property_id": property_id,
                        "amount": space.price // 2,
                    }
                )
            if state.mortgaged and player.money >= self._unmortgage_cost(property_id):
                actions.append(
                    {
                        "type": "unmortgage",
                        "property_id": property_id,
                        "amount": self._unmortgage_cost(property_id),
                    }
                )
            if self._can_build(player, property_id):
                actions.append(
                    {
                        "type": "build",
                        "property_id": property_id,
                        "amount": self.house_cost[space.color],
                    }
                )
        return actions

    def perform(self, player_id: str, action: str, **payload: Any) -> dict[str, Any]:
        self._require_turn(player_id)
        allowed = {item["type"] for item in self.legal_actions(player_id)}
        if action not in allowed:
            raise RuleError(f"当前不能执行动作: {action}")
        if action == "roll":
            self._roll()
        elif action == "pay_bail":
            self._pay_bail()
        elif action == "use_jail_card":
            self._use_jail_card()
        elif action == "buy":
            self._buy_pending()
        elif action == "pass":
            self._start_auction()
        elif action == "auction_bid":
            self._auction_bid(int(payload.get("amount", 0)))
        elif action == "auction_pass":
            self._auction_pass()
        elif action == "build":
            self._build(payload.get("property_id", ""))
        elif action == "sell_house":
            self._sell_house(payload.get("property_id", ""))
        elif action == "mortgage":
            self._mortgage(payload.get("property_id", ""))
        elif action == "unmortgage":
            self._unmortgage(payload.get("property_id", ""))
        elif action == "declare_bankruptcy":
            self._bankrupt(self.current_player)
        self._check_limits()
        return self.snapshot()

    def _roll(self):
        player = self.current_player
        if player.in_jail:
            self._roll_from_jail()
            return
        d1, d2 = self.rng.randint(1, 6), self.rng.randint(1, 6)
        self.last_roll = [d1, d2]
        self.last_roll_was_double = d1 == d2
        self._emit(
            "roll",
            f"{player.name} 掷出 {d1} + {d2} = {d1 + d2}",
            player_id=player.id,
            dice=[d1, d2],
            total=d1 + d2,
        )
        if self.last_roll_was_double:
            self.doubles_count += 1
            if self.doubles_count >= 3:
                self._send_to_jail(player, "连续三次掷出相同点数")
                self._finish_turn(force=True)
                return
        else:
            self.doubles_count = 0
        self._move(player, d1 + d2)
        self._resolve_landing(player, dice_total=d1 + d2)

    def _roll_from_jail(self):
        player = self.current_player
        d1, d2 = self.rng.randint(1, 6), self.rng.randint(1, 6)
        self.last_roll = [d1, d2]
        player.jail_turns += 1
        self._emit(
            "roll",
            f"{player.name} 尝试出狱：{d1} + {d2}",
            player_id=player.id,
            dice=[d1, d2],
            total=d1 + d2,
        )
        if d1 == d2:
            player.in_jail = False
            player.jail_turns = 0
            self.last_roll_was_double = False
            self._emit("jail_exit", f"{player.name} 掷出相同点数并离开监狱")
            self._move(player, d1 + d2)
            self._resolve_landing(player, dice_total=d1 + d2)
            return
        if player.jail_turns >= 3:
            self._charge(player, 50, None, "三回合后强制保释")
            if self.phase == "DEBT":
                self.pending["continuation"] = {
                    "type": "jail_release_move",
                    "steps": d1 + d2,
                }
                return
            player.in_jail = False
            player.jail_turns = 0
            self._move(player, d1 + d2)
            self._resolve_landing(player, dice_total=d1 + d2)
            return
        self._finish_turn(force=True)

    def _pay_bail(self):
        player = self.current_player
        player.money -= 50
        player.in_jail = False
        player.jail_turns = 0
        self._emit("jail_exit", f"{player.name} 支付 $50 保释金")

    def _use_jail_card(self):
        player = self.current_player
        player.jail_cards -= 1
        player.in_jail = False
        player.jail_turns = 0
        self._emit("jail_exit", f"{player.name} 使用出狱卡")

    def _move(self, player: PlayerState, steps: int):
        old_pos = player.pos
        player.pos = (player.pos + steps) % len(self.board)
        self._emit(
            "move",
            f"{player.name} 前进 {steps} 格",
            player_id=player.id,
            from_pos=old_pos,
            to_pos=player.pos,
            steps=steps,
            direct=False,
        )
        if steps > 0 and player.pos < old_pos:
            player.money += self.go_salary
            self._emit("money", f"{player.name} 经过起点 +${self.go_salary}", player_id=player.id, amount=self.go_salary)

    def _move_to(self, player: PlayerState, pos: int, collect_go: bool):
        old_pos = player.pos
        player.pos = pos
        self._emit(
            "move",
            f"{player.name} 移动到 {self.board[pos].name}",
            player_id=player.id,
            from_pos=old_pos,
            to_pos=player.pos,
            steps=None,
            direct=True,
        )
        if collect_go and pos < old_pos:
            player.money += self.go_salary
            self._emit("money", f"{player.name} 经过起点 +${self.go_salary}", player_id=player.id, amount=self.go_salary)

    def _resolve_landing(self, player: PlayerState, dice_total: int | None = None, depth: int = 0):
        if depth > 4:
            raise RuleError("卡牌移动结算层级过深")
        space = self.board[player.pos]
        self._emit("land", f"{player.name} 到达 {space.name}", player_id=player.id, space_id=space.id)
        if space.type in {"go", "jail", "free_parking"}:
            self._finish_turn()
            return
        if space.type == "go_to_jail":
            self._send_to_jail(player, "落在前往监狱格")
            self._finish_turn(force=True)
            return
        if space.type == "tax":
            self._charge(player, space.base_rent, None, f"缴纳{space.name}")
            if self.phase != "DEBT":
                self._finish_turn()
            return
        if space.type in {"chance", "chest"}:
            self._draw_and_apply(player, self.chance if space.type == "chance" else self.chest, depth)
            return
        state = self.properties[space.id]
        if state.owner_id is None:
            self.phase = "PURCHASE"
            self.pending = {"type": "purchase", "property_id": space.id}
            self._emit("purchase_offer", f"{space.name} 可购买，价格 ${space.price}", property_id=space.id)
            return
        if state.owner_id == player.id or state.mortgaged:
            self._finish_turn()
            return
        rent = self.calculate_rent(space.id, dice_total)
        owner = self.player_by_id(state.owner_id)
        monopoly = space.type == "property" and state.houses == 0 and self.owns_color(owner.id, space.color)
        suffix = "（垄断基础租金 ×2）" if monopoly else ""
        self._charge(player, rent, owner, f"向 {owner.name} 支付 {space.name} 租金{suffix}")
        if self.phase != "DEBT":
            self._finish_turn()

    def _draw_and_apply(
        self,
        player: PlayerState,
        deck: list[tuple[str, dict[str, Any], str]],
        depth: int,
    ):
        card = deck.pop(0)
        deck.append(card)
        kind, data, text = card
        self._emit("card", f"{player.name} 抽到：{text}", player_id=player.id)
        if kind == "money":
            amount = int(data["amount"])
            if amount >= 0:
                player.money += amount
                self._emit("money", f"{player.name} +${amount}", player_id=player.id, amount=amount)
                self._finish_turn()
            else:
                self._charge(player, -amount, None, text)
                if self.phase != "DEBT":
                    self._finish_turn()
            return
        if kind == "jail":
            self._send_to_jail(player, "卡牌效果")
            self._finish_turn(force=True)
            return
        if kind == "jail_card":
            player.jail_cards += 1
            self._finish_turn()
            return
        if kind == "repairs":
            amount = 0
            for property_id in player.properties:
                houses = self.properties[property_id].houses
                amount += data["hotel"] if houses == 5 else houses * data["house"]
            self._charge(player, amount, None, "维修费")
            if self.phase != "DEBT":
                self._finish_turn()
            return
        if kind == "move":
            target = (
                self.space_index[str(data["space_id"])]
                if "space_id" in data
                else int(data["pos"])
            )
            self._move_to(player, target, bool(data.get("collect_go")))
            self._resolve_landing(player, depth=depth + 1)
            return
        if kind == "move_relative":
            self._move(player, int(data["steps"]))
            self._resolve_landing(player, depth=depth + 1)

    def _charge(
        self,
        payer: PlayerState,
        amount: int,
        recipient: PlayerState | None,
        reason: str,
    ):
        if amount <= 0:
            return
        payer.money -= amount
        if recipient:
            recipient.money += amount
        self._emit(
            "money",
            f"{payer.name} {reason} -${amount}",
            player_id=payer.id,
            recipient_id=recipient.id if recipient else None,
            amount=-amount,
        )
        if payer.money < 0:
            self.phase = "DEBT"
            self.pending = {
                "type": "debt",
                "creditor_id": recipient.id if recipient else None,
            }
            self._emit("debt", f"{payer.name} 现金不足，需要处置资产")

    def _buy_pending(self):
        player = self.current_player
        property_id = self.pending["property_id"]
        space = self.space_by_id[property_id]
        player.money -= space.price
        player.properties.append(property_id)
        self.properties[property_id].owner_id = player.id
        self.last_meaningful_round = self.round
        self._emit("buy", f"{player.name} 以 ${space.price} 购买 {space.name}", property_id=property_id)
        self.pending = None
        self._finish_turn()

    def _start_auction(self):
        property_id = self.pending["property_id"]
        initiator_id = self.current_player.id
        active = [player.id for player in self.players if not player.bankrupt and player.money >= 10]
        if not active:
            self.pending = None
            self._finish_turn()
            return
        self.phase = "AUCTION"
        self.pending = {
            "type": "auction",
            "property_id": property_id,
            "active": active,
            "leader_id": None,
            "current_bid": 0,
            "bidder_id": active[0],
            "initiator_id": initiator_id,
        }
        self._emit("auction_started", f"{self.space_by_id[property_id].name} 进入拍卖", property_id=property_id)
        self._sync_auction_turn()

    def _auction_bid(self, amount: int):
        auction = self.pending
        bidder = self.current_player if auction["bidder_id"] == self.current_player.id else self.player_by_id(auction["bidder_id"])
        minimum = max(10, auction["current_bid"] + 10)
        if amount < minimum:
            raise RuleError(f"出价至少为 ${minimum}")
        if amount > bidder.money:
            raise RuleError("现金不足")
        auction["current_bid"] = amount
        auction["leader_id"] = bidder.id
        self._emit("auction_bid", f"{bidder.name} 出价 ${amount}", player_id=bidder.id, amount=amount)
        self._next_auction_bidder(bidder.id)

    def _auction_pass(self):
        auction = self.pending
        bidder_id = auction["bidder_id"]
        bidder = self.player_by_id(bidder_id)
        auction["active"].remove(bidder_id)
        self._emit("auction_pass", f"{bidder.name} 退出拍卖", player_id=bidder.id)
        self._sync_auction_turn()

    def _next_auction_bidder(self, after_id: str):
        auction = self.pending
        candidates = [pid for pid in auction["active"] if pid != auction["leader_id"]]
        if not candidates:
            self._finish_auction()
            return
        ordered = auction["active"]
        start = ordered.index(after_id) if after_id in ordered else -1
        for offset in range(1, len(ordered) + 1):
            candidate = ordered[(start + offset) % len(ordered)]
            if candidate != auction["leader_id"]:
                auction["bidder_id"] = candidate
                self._sync_auction_turn()
                return

    def _sync_auction_turn(self):
        auction = self.pending
        leader_id = auction["leader_id"]
        if not auction["active"]:
            self._finish_auction()
            return
        if leader_id and auction["active"] == [leader_id]:
            self._finish_auction()
            return
        if auction["bidder_id"] not in auction["active"] or auction["bidder_id"] == leader_id:
            self._next_auction_bidder(auction["bidder_id"])
            return
        self.current_index = next(
            index for index, player in enumerate(self.players) if player.id == auction["bidder_id"]
        )

    def _finish_auction(self):
        auction = self.pending
        property_id = auction["property_id"]
        leader_id = auction["leader_id"]
        if leader_id:
            winner = self.player_by_id(leader_id)
            amount = auction["current_bid"]
            winner.money -= amount
            winner.properties.append(property_id)
            self.properties[property_id].owner_id = winner.id
            self.last_meaningful_round = self.round
            self._emit("auction_won", f"{winner.name} 以 ${amount} 拍得 {self.space_by_id[property_id].name}")
        else:
            self._emit("auction_unsold", f"{self.space_by_id[property_id].name} 流拍")
        initiator_id = auction["initiator_id"]
        self.current_index = next(
            index for index, player in enumerate(self.players) if player.id == initiator_id
        )
        self.pending = None
        self._finish_turn()

    def _can_build(self, player: PlayerState, property_id: str) -> bool:
        if property_id not in player.properties:
            return False
        space = self.space_by_id[property_id]
        state = self.properties[property_id]
        if space.type != "property" or state.mortgaged or state.houses >= 5:
            return False
        group = self.color_groups[space.color]
        if not self.owns_color(player.id, space.color):
            return False
        if any(self.properties[item].mortgaged for item in group):
            return False
        minimum = min(self.properties[item].houses for item in group)
        return state.houses == minimum and player.money >= self.house_cost[space.color]

    def _build(self, property_id: str):
        player = self.current_player
        if not self._can_build(player, property_id):
            raise RuleError("该地产当前不能建房")
        space = self.space_by_id[property_id]
        cost = self.house_cost[space.color]
        player.money -= cost
        self.properties[property_id].houses += 1
        self.last_meaningful_round = self.round
        label = "酒店" if self.properties[property_id].houses == 5 else "房屋"
        self._emit("build", f"{player.name} 在 {space.name} 建造{label} -${cost}", property_id=property_id)
        self._resume_debt_if_paid()

    def _can_sell_house(self, property_id: str) -> bool:
        state = self.properties[property_id]
        space = self.space_by_id[property_id]
        if state.houses <= 0 or space.type != "property":
            return False
        maximum = max(self.properties[item].houses for item in self.color_groups[space.color])
        return state.houses == maximum

    def _sell_house(self, property_id: str):
        if not self._can_sell_house(property_id):
            raise RuleError("必须从建筑最多的地产开始出售")
        player = self.current_player
        space = self.space_by_id[property_id]
        amount = self.house_cost[space.color] // 2
        self.properties[property_id].houses -= 1
        player.money += amount
        self._emit("sell_house", f"{player.name} 出售 {space.name} 的建筑 +${amount}")
        self._resume_debt_if_paid()

    def _color_has_no_buildings(self, color: str) -> bool:
        if not color:
            return True
        return all(self.properties[item].houses == 0 for item in self.color_groups[color])

    def _mortgage(self, property_id: str):
        player = self.current_player
        if property_id not in player.properties:
            raise RuleError("你不拥有该地产")
        state = self.properties[property_id]
        space = self.space_by_id[property_id]
        if state.mortgaged or state.houses or not self._color_has_no_buildings(space.color):
            raise RuleError("该地产当前不能抵押")
        amount = space.price // 2
        state.mortgaged = True
        player.money += amount
        self._emit("mortgage", f"{player.name} 抵押 {space.name} +${amount}")
        self._resume_debt_if_paid()

    def _unmortgage_cost(self, property_id: str) -> int:
        return int((self.space_by_id[property_id].price // 2) * 1.1 + 0.5)

    def _unmortgage(self, property_id: str):
        player = self.current_player
        state = self.properties[property_id]
        cost = self._unmortgage_cost(property_id)
        if property_id not in player.properties or not state.mortgaged or player.money < cost:
            raise RuleError("当前不能赎回该地产")
        player.money -= cost
        state.mortgaged = False
        self._emit("unmortgage", f"{player.name} 赎回 {self.space_by_id[property_id].name} -${cost}")

    def _resume_debt_if_paid(self):
        if self.phase == "DEBT" and self.current_player.money >= 0:
            continuation = (self.pending or {}).get("continuation")
            self._emit("debt_cleared", f"{self.current_player.name} 已清偿债务")
            self.pending = None
            self.phase = "ROLL"
            if continuation and continuation["type"] == "jail_release_move":
                player = self.current_player
                player.in_jail = False
                player.jail_turns = 0
                steps = int(continuation["steps"])
                self._move(player, steps)
                self._resolve_landing(player, dice_total=steps)
                return
            self._finish_turn()

    def _bankrupt(self, player: PlayerState):
        creditor_id = self.pending.get("creditor_id") if self.pending else None
        creditor = self.player_by_id(creditor_id) if creditor_id else None
        player.bankrupt = True
        for property_id in list(player.properties):
            state = self.properties[property_id]
            state.houses = 0
            state.mortgaged = False
            if creditor:
                state.owner_id = creditor.id
                creditor.properties.append(property_id)
            else:
                state.owner_id = None
            player.properties.remove(property_id)
        self.last_meaningful_round = self.round
        self._emit("bankrupt", f"{player.name} 宣告破产")
        self.pending = None
        if len([item for item in self.players if not item.bankrupt]) <= 1:
            self._finish_game("last_player")
        else:
            self.phase = "ROLL"
            self._finish_turn(force=True)

    def _send_to_jail(self, player: PlayerState, reason: str):
        old_pos = player.pos
        player.pos = self.jail_index
        player.in_jail = True
        player.jail_turns = 0
        self.doubles_count = 0
        self.last_roll_was_double = False
        self._emit(
            "move",
            f"{player.name} 移动到监狱",
            player_id=player.id,
            from_pos=old_pos,
            to_pos=player.pos,
            steps=None,
            direct=True,
        )
        self._emit("jail", f"{player.name} 被送入监狱：{reason}", player_id=player.id)

    def _finish_turn(self, force: bool = False):
        if self.result or self.phase == "DEBT":
            return
        if self.last_roll_was_double and not force and not self.current_player.in_jail:
            self.phase = "ROLL"
            self.pending = None
            self._emit("extra_turn", f"{self.current_player.name} 获得额外回合")
            return
        self.last_roll_was_double = False
        self.doubles_count = 0
        self.phase = "ROLL"
        self.pending = None
        old_index = self.current_index
        next_index = old_index
        while True:
            next_index = (next_index + 1) % len(self.players)
            if not self.players[next_index].bankrupt:
                break
        if next_index <= old_index:
            self.round += 1
        self.current_index = next_index
        self.turn += 1
        self._check_limits()

    def _check_limits(self):
        if self.result:
            return
        if time.time() - self.started_at >= self.max_seconds:
            self._finish_game("time_limit")
        elif self.round > self.max_rounds:
            self._finish_game("round_limit")
        elif self.round - self.last_meaningful_round >= self.stall_round_limit:
            self._finish_game("stalled")

    def net_worth(self, player: PlayerState) -> int:
        value = player.money
        for property_id in player.properties:
            state = self.properties[property_id]
            space = self.space_by_id[property_id]
            if not state.mortgaged:
                value += space.price // 2
            if space.color:
                value += state.houses * (self.house_cost[space.color] // 2)
        return value

    def _finish_game(self, reason: str):
        rankings = sorted(
            [
                {
                    "player_id": player.id,
                    "name": player.name,
                    "bankrupt": player.bankrupt,
                    "net_worth": self.net_worth(player),
                    "money": player.money,
                }
                for player in self.players
            ],
            key=lambda item: (not item["bankrupt"], item["net_worth"]),
            reverse=True,
        )
        self.result = {"reason": reason, "winner_id": rankings[0]["player_id"], "rankings": rankings}
        self.phase = "FINISHED"
        self.finished_at = time.time()
        self._emit("game_finished", f"{rankings[0]['name']} 获胜", reason=reason)

    def events_since(self, after_seq: int = 0) -> list[dict[str, Any]]:
        return [event for event in self.events if event["seq"] > after_seq]

    def snapshot(self) -> dict[str, Any]:
        self._check_limits()
        elapsed_seconds = max(0, time.time() - self.started_at)
        seconds_remaining = max(0, ceil(self.max_seconds - elapsed_seconds))
        properties = []
        for space in self.board:
            item = asdict(space)
            if space.id in self.properties:
                state = self.properties[space.id]
                item.update(asdict(state))
                item["rent"] = self.calculate_rent(space.id)
                item["monopoly"] = bool(
                    state.owner_id
                    and space.type == "property"
                    and self.owns_color(state.owner_id, space.color)
                )
            properties.append(item)
        return {
            "mode": self.mode,
            "mode_name": MODE_DEFINITIONS[self.mode]["name"],
            "map_id": self.map_id,
            "map_name": self.map_name,
            "goal": (
                f"在 {self.max_rounds} 轮或 {self.max_seconds // 60} 分钟内取得最高净资产"
                if self.mode == "classroom"
                else "成为最后未破产玩家，或在限制结束时取得最高净资产"
            ),
            "phase": self.phase,
            "turn": self.turn,
            "round": self.round,
            "max_rounds": self.max_rounds,
            "remaining_rounds": 0 if self.result else max(0, self.max_rounds - self.round + 1),
            "started_at": self.started_at,
            "elapsed_seconds": int(elapsed_seconds),
            "max_seconds": self.max_seconds,
            "seconds_remaining": seconds_remaining,
            "current_player_id": None if self.result else self.current_player.id,
            "last_roll": self.last_roll,
            "pending": self.pending,
            "players": [
                {
                    **asdict(player),
                    "net_worth": self.net_worth(player),
                    "legal_actions": self.legal_actions(player.id),
                }
                for player in self.players
            ],
            "board": properties,
            "color_groups": self.color_groups,
            "result": self.result,
            "event_seq": self.event_seq,
            "recent_events": self.events[-24:],
        }
