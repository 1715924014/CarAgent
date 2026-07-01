# CarAgent

CarAgent 是一个可在本地运行的车载智能对话 Agent MVP。它使用 LangGraph 编排需求识别、意图规划、安全校验、工具执行与回复生成，并提供 CLI、FastAPI、SSE 和内置驾驶舱页面。

## 阅读指南

- [操作手册](docs/操作手册.md)：从安装到完整功能体验、接口调用和故障排查。
- [项目说明](docs/项目说明.md)：理解架构、数据流、会话持久化、测试和扩展方式。

## 核心能力

- 本地规则、OpenAI 兼容 LLM、hybrid 回退三种 Planner 模式
- 空调、车窗、导航、媒体和车辆状态等模拟能力
- SafetyGateway 本地安全校验与行驶中敏感操作确认
- LangGraph 节点级 SSE 事件流
- SQLite 会话持久化、24 小时默认空闲 TTL 和重启恢复
- 单次流式请求驱动的内置驾驶舱页面

## 快速开始

需要 Python 3.12 或更高版本。PowerShell：

```powershell
conda activate caragent
python -m pip install -r requirements.txt
python -m pip install -e . --no-build-isolation
$env:CAR_AGENT_AGENT_MODE="rules"
python -m uvicorn car_agent.api:app --host 127.0.0.1 --port 8000
```

打开 `http://127.0.0.1:8000/`。规则模式不需要 API Key。

## 验证项目

```powershell
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

## 常用配置

```powershell
$env:CAR_AGENT_SESSION_DB=".car_agent/sessions.db"
$env:CAR_AGENT_SESSION_TTL_SECONDS="86400"
$env:CAR_AGENT_AGENT_MODE="rules"  # rules、hybrid 或 llm
$env:OPENAI_API_KEY="<your-key>"
$env:OPENAI_BASE_URL="<optional-openai-compatible-endpoint>"
$env:OPENAI_MODEL="gpt-4.1-mini"
```

MySQL 和 Redis 尚未接入运行时；迁移边界和建议步骤见[项目说明](docs/项目说明.md#替换存储与引入-redis)。

## 设计资料

历史设计与实施计划保存在 `docs/superpowers/specs/` 和 `docs/superpowers/plans/`，适合追溯功能决策。
