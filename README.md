# CarAgent

车载智能对话数字人 Agent MVP。

## 当前目标

本项目实现一个本地可运行的车载 Agent 垂直切片：

- 文本输入模拟语音入口
- LangGraph 状态图编排对话流程
- 默认规则型 planner，可选 OpenAI 兼容 LLM/hybrid 模式
- 本地安全网关裁决控车命令
- 车辆能力模拟器执行工具
- Mock 联网问答和车辆知识问答
- FastAPI REST、SSE 和内置前端驾驶舱

## 安装依赖

PowerShell:

```powershell
conda activate caragent
python -m pip install -r requirements.txt
python -m pip install -e . --no-build-isolation
```

如果使用 Codex 内置 Python，也可以替换为对应的 `python.exe` 绝对路径。

## 运行测试

PowerShell:

```powershell
conda activate caragent
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

## 运行 CLI Demo

PowerShell:

```powershell
conda activate caragent
python -m car_agent.cli
```

示例输入：

```text
把空调调到 24 度
打开副驾车窗一点
导航到最近的充电站
今天天气怎么样
胎压报警是什么意思
当前车辆状态怎么样
```

## 运行 HTTP API 和前端驾驶舱

PowerShell:

```powershell
conda activate caragent
python -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

启动后打开：

```text
http://127.0.0.1:8000/
```

前端驾驶舱可以直观看到：

- 对话命令和数字人回复
- LangGraph 节点流转
- SafetyGateway 安全网关状态
- 车辆状态实时变化
- `/chat/stream` 事件时间线

## 智能交互层

系统会先识别用户真实需求，再决定回答、追问、建议下一步或执行车控工具：

- `我想要去大理游玩，帮我规划一下路线`：返回路线/游玩建议，不直接导航。
- `开始导航`：如果上一轮有导航建议，才执行导航工具。
- `车里有点闷`：先建议通风并询问是否打开车窗。
- `导航到大理`：明确导航命令会直接进入本地工具和安全网关。

`/chat` 返回 `need_category`、`response_strategy`、`pending_suggestion`，用于判断系统为什么这样响应。

同步接口：

```text
POST http://127.0.0.1:8000/chat
```

流式接口：

```text
POST http://127.0.0.1:8000/chat/stream
Accept: text/event-stream
```

`/chat/stream` 每轮只执行一次 LangGraph。响应依次包含 `session`、当前路径实际经过的
`understanding` / `planning` / `safety` / `tool`、`final`，最后以 `result` 返回与
`/chat` 相同的完整响应。执行或持久化失败时返回 `error`，不会再返回成功的 `result`。

## 会话持久化

会话默认保存到本地 SQLite，服务重启后仍可恢复车辆状态、待确认操作和待执行建议。
空闲会话默认保留 24 小时：

```powershell
$env:CAR_AGENT_SESSION_DB = ".car_agent/sessions.db"
$env:CAR_AGENT_SESSION_TTL_SECONDS = "86400"
```

`SessionRepository` 将存储实现与 Agent 解耦。后续安装 MySQL 后可以增加对应的持久化
适配器；Redis 用于多实例缓存、分布式会话锁和 TTL，不需要修改 FastAPI、LangGraph
或前端 SSE 协议。

## Agent 模式

默认使用本地规则模式，不需要 API key：

```powershell
$env:CAR_AGENT_AGENT_MODE="rules"
```

可选模式：

```powershell
$env:CAR_AGENT_AGENT_MODE="hybrid"
$env:OPENAI_API_KEY="<your-key>"
$env:OPENAI_BASE_URL="<optional-openai-compatible-endpoint>"
$env:OPENAI_MODEL="gpt-4.1-mini"
```

没有 `OPENAI_API_KEY` 时，测试和默认运行不会访问真实模型。

### DeepSeek 测试模型流程

DeepSeek 使用 OpenAI 兼容接口时，在启动 `uvicorn` 的同一个 PowerShell 窗口里设置环境变量：

```powershell
conda activate caragent
$env:CAR_AGENT_AGENT_MODE="hybrid"
$env:OPENAI_API_KEY="<your-deepseek-key>"
$env:OPENAI_BASE_URL="https://api.deepseek.com"
$env:OPENAI_MODEL="deepseek-chat"
python -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

如果服务已经启动过，需要先停止旧的 `uvicorn` 再重新启动。Windows 里新设置的 `$env:` 只对当前 PowerShell 进程和它之后启动的子进程生效，已经运行中的服务不会自动读取新 key。

启动后可以打开下面这个地址确认运行时配置：

```text
http://127.0.0.1:8000/runtime/config
```

返回里应该能看到：

- `agent_mode` 是 `hybrid` 或 `llm`
- `api_key_configured` 是 `true`
- `base_url` 是 `https://api.deepseek.com`
- `model` 是 `deepseek-chat`

对话接口会返回 `planner_source` 和 `planner_error`：

- `planner_source: "llm"`：模型规划成功，并通过本地工具注册表和安全网关。
- `planner_source: "rules_fallback"`：已经尝试模型，但模型调用失败、返回格式非法或工具参数不安全，所以回退到规则模式。
- `planner_source: "rules"`：当前就是规则模式，通常说明服务启动时没有读到 `CAR_AGENT_AGENT_MODE=hybrid|llm`。

前端驾驶舱顶部也会显示当前模式、模型名和 key 是否已配置，方便直接判断是否接入了真实模型。

## 设计文档

- `docs/superpowers/specs/2026-06-16-car-agent-design.md`
- `docs/superpowers/plans/2026-06-16-car-agent-mvp.md`
- `docs/superpowers/specs/2026-06-22-car-agent-dashboard-design.md`
- `docs/superpowers/plans/2026-06-22-car-agent-dashboard.md`
