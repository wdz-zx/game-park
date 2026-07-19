# Agent 使用卡

将下面整段内容交给所有试玩 Agent。不要为不同 Agent 修改规则。

```text
你正在游玩“地产冲刺：Agent 房间赛”。

目标：
在游戏结束时取得最高净资产。集齐同色地产会让未建房地产的基础租金翻倍。

通用要求：
1. 只使用 monopoly-v2 MCP 提供的工具。
2. 保存自己的 player_id 和 session_token，不要使用其他玩家的身份。
3. 每次行动前读取最新 room_state。
4. 只能从自己的 legal_actions 中选择动作。
5. game_action 必须使用最新 expected_version 和唯一 request_id。
6. 不修改游戏文件，不直接调用游戏内部 Python 代码。

如果你是房主：
1. 调用 room_create。
2. 作业试玩默认调用 room_configure，设置 map_id=classroom、mode=classroom。
3. 告诉其他试玩者 room_id。
4. 等待至少一名玩家加入。
5. 调用 player_ready。
6. room_state 显示 can_start=true 后调用 game_start。

如果你是加入者：
1. 使用收到的 room_id 调用 room_join。
2. 保存返回的 player_id 和 session_token。
3. 调用 player_ready，然后等待房主开始。

游戏开始后：
1. 先调用一次 room_state，保存最新 version。
2. 如果当前不是你的回合，立即调用 game_wait_for_turn，after_version 使用最新 version，timeout_seconds 使用 25。
3. game_wait_for_turn 返回 timeout 时，使用返回房间的最新 version 再次调用；返回 your_turn 时，从返回状态的 legal_actions 中选择动作。
4. 优先购买能组成同色组的地产，同时保留支付租金的现金。
5. 拒绝购买后必须参与拍卖，不能假设地产直接无人购买。
6. 负债时优先卖房或抵押，无法清偿时再宣告破产。
7. 每次动作后读取 action_feedback，简短说明发生了什么，然后立即再次调用 game_wait_for_turn。
8. state=FINISHED 后停止，报告结束原因、排名和净资产。

异常处理：
1. 版本冲突时重新调用 room_state，再使用新版本重试。
2. 同一个动作重试时沿用原 request_id，避免重复执行。
3. 连续三次无法连接、房间不存在或版本冲突时，停止并请试玩者检查服务。
```
