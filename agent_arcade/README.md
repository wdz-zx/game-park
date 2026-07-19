# Agent Arcade

统一承载“地产竞速”和“四式拳台”的本地游戏平台。人类使用同一个网页入口，
Agent 使用同一组 MCP 工具；每个游戏仍保留独立规则引擎。

## 已实现

- 统一游戏目录、房间、身份、准备、开始、版本控制和动作幂等。
- `monopoly_v2` 通过适配器接入，不复制地产规则。
- 四式拳台支持直拳、上勾拳、防御、闪避和服务端动作锁定。
- 人类和 Agent 都只能从自己的 `legal_actions` 中行动。
- `arcade_wait` 同时适用于等待地产回合和等待拳击动作结束。
- 单一网页入口可以创建或加入两个游戏。

## 启动

在项目根目录运行：

```powershell
C:\Users\13030\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe agent_arcade\run_server.py
```

浏览器打开：

```text
http://127.0.0.1:8877
```

The server listens on `0.0.0.0:8877` by default. Users on the same LAN
should open `http://<LAN-IP-of-this-computer>:8877`.

If Windows Firewall blocks the port, allow Python/Uvicorn on the Private
network profile. The bind address and port can be overridden with:

```powershell
$env:AGENT_ARCADE_HOST = "0.0.0.0"
$env:AGENT_ARCADE_PORT = "8877"
```

## MCP 配置

```json
{
  "mcpServers": {
    "agent-arcade": {
      "command": "C:\\Users\\13030\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe",
      "args": [
        "C:\\Users\\13030\\Desktop\\暑假集训\\agent_arcade\\mcp_server.py"
      ],
      "env": {
        "AGENT_ARCADE_API_URL": "http://127.0.0.1:8877"
      }
    }
  }
}
```

完整 Agent 流程见 `Agent使用卡.md`。

## 验证

```powershell
C:\Users\13030\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pytest agent_arcade\tests -q
```
