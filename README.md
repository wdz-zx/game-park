# Game Park

统一承载“地产竞速”和“四按钮动作拳击”的游戏平台。

## 目录

```text
agent_arcade/       统一游戏平台：房间、Web API、WebSocket、网页和 MCP
monopoly_v2/        地产竞速规则引擎及其独立测试
docs/               产品需求文档
```

## 当前入口

从仓库根目录启动统一平台：

```powershell
python agent_arcade/run_server.py
```

默认监听 `0.0.0.0:8877`。

- 本机访问：`http://127.0.0.1:8877`
- 局域网访问：`http://<本机局域网IP>:8877`

## 开发入口

- 平台 API、WebSocket：`agent_arcade/server/app.py`
- 房间和玩家状态：`agent_arcade/server/room_manager.py`
- 游戏注册：`agent_arcade/games/registry.py`
- 拳击规则：`agent_arcade/games/boxing.py`
- 地产竞速适配器：`agent_arcade/games/monopoly.py`
- 地产竞速核心规则：`monopoly_v2/server/game_engine.py`
- 网页入口：`agent_arcade/web/index.html`
- 网页交互：`agent_arcade/web/app.js`
- Agent MCP：`agent_arcade/mcp_server.py`

## 测试

```powershell
python -m pytest agent_arcade/tests -q
python -m pytest monopoly_v2/tests -q
```

## 新增游戏

1. 在 `agent_arcade/games/` 实现一个 `GameAdapter`。
2. 在 `agent_arcade/games/registry.py` 注册游戏。
3. 在 `agent_arcade/web/` 增加对应的界面。
4. 在 `agent_arcade/tests/` 增加规则、异常输入和 Agent 行为测试。

旧课程资料、历史 Demo 和压缩包仍保留在仓库外的上级目录，不作为当前平台代码提交。
