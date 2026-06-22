# CarAgent

车载智能对话数字人 Agent MVP。

## 当前目标

本项目先实现一个本地可运行的 MVP 垂直切片：
- 文本输入模拟语音入口
- 规则型 Agent 模拟云端编排
- 本地安全网关裁决控车命令
- 车辆能力模拟器执行工具
- Mock 联网问答和车辆知识问答
- 对话运行时输出数字人播报文案

## 运行测试

PowerShell:

```powershell
$env:PYTHONPATH="src"; C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m unittest discover -s tests -v
```

如果 Python 已在 PATH 上，也可以运行：

```powershell
$env:PYTHONPATH="src"; python -m unittest discover -s tests -v
```

## 运行 Demo

PowerShell:

```powershell
$env:PYTHONPATH="src"; C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m car_agent.cli
```

## 安装依赖

PowerShell:

```powershell
C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pip install -r requirements.txt
C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pip install -e .
```

如果当前环境不能访问 PyPI，但依赖已经通过 `requirements.txt` 安装完成，可以关闭隔离构建：

```powershell
C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m pip install -e . --no-build-isolation
```

## 运行 HTTP API

PowerShell:

```powershell
$env:PYTHONPATH="src"; C:\Users\hbx78\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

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

示例输入：

```text
把空调调到 24 度
打开副驾车窗一点
今天目的地天气怎么样
胎压报警是什么意思
放点轻音乐
```

## 设计文档

- docs/superpowers/specs/2026-06-16-car-agent-design.md
- docs/superpowers/plans/2026-06-16-car-agent-mvp.md
