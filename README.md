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

同步接口：

```text
POST http://127.0.0.1:8000/chat
```

流式接口：

```text
POST http://127.0.0.1:8000/chat/stream
Accept: text/event-stream
```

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

## 设计文档

- `docs/superpowers/specs/2026-06-16-car-agent-design.md`
- `docs/superpowers/plans/2026-06-16-car-agent-mvp.md`
- `docs/superpowers/specs/2026-06-22-car-agent-dashboard-design.md`
- `docs/superpowers/plans/2026-06-22-car-agent-dashboard.md`
