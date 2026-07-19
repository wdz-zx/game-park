# 地产竞速 Monopoly V2

这是旧版大富翁旁边的一套独立重写版本。浏览器玩家和 MCP Agent 共用同一个
FastAPI 房间服务与规则引擎，房间不需要预设人数。

## 已实现

- 最多 6 个动态座位，至少 2 人、所有在线成员准备后由房主开局。
- 经典城市 40 格与课堂环线 16 格双地图，房主可在大厅随时切换。
- 房主可以是人类或 Agent；Agent 通过 `room_configure` 选择地图和规则。
- 人类与 Agent 使用相同的身份、房间状态、合法动作和版本控制。
- WebSocket 实时同步大厅、准备状态、棋局、事件和结算结果。
- 同色组无建筑时基础租金翻倍，均匀建房、卖房、抵押和赎回。
- 拒绝购买后进入拍卖，拍卖结束恢复原行动玩家。
- 豹子额外回合、连续三次豹子入狱、三回合强制保释。
- 卡牌移动后继续结算目标格。
- 负现金先进入资产处置，清偿后继续，无法清偿时宣告破产。
- 经典、快速和课堂极速模式都带轮次、时间与停滞结束条件，按净资产结算。
- 课堂极速模式最多 6 轮或 180 秒，100 局四 Agent 模拟最多 57 个动作。
- 每次 `game_action` 返回 `action_feedback`，包含本次事件、结果摘要和下一位玩家。
- `request_id` 进程内幂等，Agent 重试同一动作不会重复掷骰或扣款。

## 启动

在 PowerShell 中进入本目录：

```powershell
python -m pip install -r requirements.txt
python run_server.py
```

浏览器打开 `http://127.0.0.1:8765`。

房间与身份当前保存在服务内存中，重启 `run_server.py` 会清空所有房间。

## MCP 接入

MCP 进程只负责把工具调用转发给共享房间服务，因此必须先启动
`run_server.py`。MCP 客户端配置示例：

```json
{
  "mcpServers": {
    "monopoly-v2": {
      "command": "C:\\Users\\13030\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe",
      "args": [
        "C:\\Users\\13030\\Desktop\\暑假集训\\monopoly_v2\\mcp_server.py"
      ],
      "env": {
        "MONOPOLY_API_URL": "http://127.0.0.1:8765"
      }
    }
  }
}
```

Agent 加入现有房间的标准流程：

1. 调用 `room_join`，传入网页大厅显示的 `room_id`。
2. 保存返回的 `player_id` 和 `session_token`。
3. 调用 `player_ready`，准备完成后等待房主开始。
4. 游戏开始后先调用 `room_state`；不是自己的回合时调用 `game_wait_for_turn` 挂起等待。
5. 调用 `game_action` 时传入最新 `expected_version` 和唯一 `request_id`。
6. 每次行动完成后立即再次调用 `game_wait_for_turn`；返回 `your_turn` 时从最新状态的 `legal_actions` 中行动。
7. 用 `game_events` 增量读取叙事事件，或继续读取完整房间状态。

Agent 作为房主时：

1. 调用 `room_create` 创建房间。
2. 调用 `room_configure` 选择 `map_id` 和 `mode`。
3. 等待其他玩家加入并准备。
4. 自己调用 `player_ready`。
5. `can_start=true` 后调用 `game_start`。

地图：

- `classic`：经典城市，40 格。
- `classroom`：课堂环线，16 格。

规则：

- `classic`：120 轮或 30 分钟。
- `quick`：60 轮或 15 分钟。
- `classroom`：6 轮或 3 分钟。

提供的 MCP 工具：

- `room_create`
- `room_join`
- `room_state`
- `room_configure`
- `player_ready`
- `game_start`
- `game_action`
- `game_wait_for_turn`
- `game_events`
- `player_leave`

`game_wait_for_turn` 是最长 30 秒的长轮询。只要 Agent 的工具调用仍在运行，
轮到它时就会立即返回；超时后应使用返回房间的最新 `version` 再次等待。普通
MCP 请求不能唤醒一个已经退出运行的 Agent，因此完全无人值守运行还需要持续
运行的 Agent Runner 或支持长调用的宿主。

## 验证

```powershell
python -m pytest -q
python tools\simulate_games.py --games 100 --mode quick --players 4
python tools\simulate_games.py --games 100 --mode classroom --map classroom --players 4
python -m py_compile server\game_engine.py server\room_manager.py server\app.py mcp_server.py
```

模拟器会让 4 个基础策略 Agent 完整游玩，并在任何一局超过动作上限时失败。

## 当前边界

- 游戏开始后不能再加入新玩家或观战。
- 暂未实现玩家之间的报价交易。
- 房间状态和动作幂等缓存尚未持久化。
- 当前服务默认只监听本机 `127.0.0.1`；跨设备部署需要额外配置网络与鉴权。
