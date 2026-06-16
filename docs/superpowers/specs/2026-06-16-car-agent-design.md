# 车载智能对话数字人 Agent 研发落地设计

## 1. 建设目标与设计原则

本设计面向“车机 + 云端混合部署、网络基本畅通”的智能对话数字人 Agent 系统。系统以车内语音和数字人为主要交互入口，统一承接车辆控制、联网问答、车辆知识问答、座舱服务和自然反馈，目标是提升用户乘车体验，同时保证控车链路安全、可解释、可降级。

这不是普通聊天机器人系统。它涉及车辆物理动作、座舱状态、网络服务、知识检索、持续更新和审计追踪，因此设计从一开始遵循以下原则：

- 云端负责理解和编排，车端负责安全和执行。
- 数字人负责自然反馈，不直接拥有控车权限。
- 车辆控制必须本地闭环，不能由云端 LLM 直接驱动车辆。
- 所有控车能力必须通过车辆能力抽象层暴露为原子工具。
- Agent 输出视为候选计划，安全网关负责最终裁决。
- 系统必须具备网络异常下的明确降级路径。
- 关键链路必须可观测、可审计、可回放。

核心结论是：数字人是交互外壳，Agent 是智能编排中枢，安全网关是执行裁判，车辆能力层是唯一控车入口。

## 2. MVP 范围与非目标

MVP 先验证“理解、裁决、执行、反馈”的完整闭环，不追求一开始覆盖完整智能座舱生态。

### 2.1 MVP 能力范围

第一版建议覆盖四类能力：

1. 基础控车
   - 空调温度与风量
   - 车窗开合
   - 座椅加热或座椅位置
   - 灯光模式
   - 媒体播放
   - 导航目的地设置

2. 车辆状态查询
   - 车内温度
   - 空调状态
   - 车窗状态
   - 剩余电量或油量
   - 续航
   - 胎压
   - 门锁状态

3. 联网问答
   - 天气
   - 路况
   - 附近 POI
   - 充电站
   - 新闻摘要
   - 目的地相关信息

4. 车辆知识问答
   - 车主手册
   - 功能说明
   - 故障灯解释
   - 保养说明
   - 品牌 FAQ

### 2.2 典型用户场景

MVP 至少覆盖以下场景：

```text
把空调调到 24 度
打开副驾车窗一点
导航到最近的充电站
今天目的地天气怎么样
胎压报警是什么意思
我有点冷
放点轻音乐
刚才那个充电站远吗
```

这些场景同时覆盖直接命令、模糊意图、多轮指代、联网查询、车辆知识问答和自然反馈。

### 2.3 MVP 非目标

第一版不开放以下能力：

- 动力系统控制
- 制动、转向或驾驶辅助控制
- 自动驾驶控制
- 远程控车
- 支付闭环
- 完整售后工单
- 复杂长期人格画像
- 全量第三方应用生态接入
- 多账号家庭共享

这些能力可以进入后续阶段，但不应干扰第一版安全闭环验证。

## 3. 总体系统架构

系统采用七层结构：

```text
数字人表现层
语音交互层
车端对话运行时
本地安全网关
车辆能力抽象层
云端 Agent 层
运维治理层
```

### 3.1 数字人表现层

数字人表现层负责用户可感知反馈，包括表情、口型、字幕、播报状态、等待状态和失败提示。它不判断命令是否可执行，也不直接调用车辆接口。

### 3.2 语音交互层

语音交互层负责唤醒、VAD、ASR、TTS 和打断检测。MVP 可以用文本输入模拟语音，但接口上要保留后续接入真实流式语音链路的位置。

### 3.3 车端对话运行时

车端对话运行时维护会话状态和交互状态，处理唤醒、聆听、理解、编排、确认、执行、播报、打断、降级和失败。

### 3.4 本地安全网关

本地安全网关负责所有控车命令的二次裁决。它检查工具白名单、参数范围、车辆状态、行驶状态、用户确认、互斥命令、冷却时间和审计记录。云端 Agent 的输出只能作为候选指令。

### 3.5 车辆能力抽象层

车辆能力抽象层是唯一控车入口。它把不同 ECU、域控、CAN 信号或第三方车机服务封装成标准工具接口，例如 `set_hvac_temperature`、`open_window`、`navigate_to`、`play_media` 和 `query_vehicle_state`。

### 3.6 云端 Agent 层

云端 Agent 层负责意图识别、工具选择、多步骤编排、联网查询、RAG 问答、短期上下文、长期偏好读取和结果汇总。它可以生成计划，但不能绕过车端安全网关。

### 3.7 运维治理层

运维治理层负责日志、指标、链路追踪、灰度发布、模型版本、工具版本、策略版本和异常回放。车载 Agent 系统必须能解释用户说了什么、Agent 判断了什么、网关为什么允许或拒绝、最终车辆执行了什么。

## 4. 模块边界与调用链

核心调用链如下：

```text
用户语音/文本
→ 数字人/语音入口
→ 车端对话运行时
→ 云端 Agent 理解与编排
→ 返回结构化意图或工具计划
→ 本地安全网关裁决
→ 车辆能力抽象层执行
→ 执行结果回执
→ 数字人播报反馈
```

控车链路必须固定为：

```text
云端建议 → 车端裁决 → 车辆执行 → 结果回执
```

禁止出现以下链路：

```text
语音识别 → LLM → 直接控制车辆
```

## 5. Agent 编排与工具接口

Agent 不直接执行动作，而是输出结构化计划。用户请求先归入以下类型：

```text
vehicle_control     车辆控制
vehicle_query       车辆状态查询
online_qa           联网问答
manual_qa           车主手册/车辆知识问答
chat                陪伴闲聊
compound_task       多步骤任务
```

### 5.1 单工具计划

对简单命令，Agent 生成单个工具计划：

```json
{
  "intent": "vehicle_control",
  "tool": "set_hvac_temperature",
  "args": {
    "zone": "front",
    "temperature_c": 24
  },
  "risk_level": "medium",
  "requires_local_gate": true,
  "user_confirmation_text": "我来把前排空调调到 24 度。"
}
```

### 5.2 多步骤计划

对多步骤任务，Agent 生成步骤编排：

```json
{
  "intent": "compound_task",
  "steps": [
    {
      "tool": "search_charging_stations",
      "args": { "near": "current_location" }
    },
    {
      "tool": "select_best_station",
      "args": { "criteria": ["distance", "availability", "charging_power"] }
    },
    {
      "tool": "navigate_to",
      "args": { "target_ref": "selected_station" },
      "requires_local_gate": true
    }
  ]
}
```

### 5.3 第一批工具

MVP 建议注册以下工具：

```text
query_vehicle_state
set_hvac_temperature
set_hvac_fan_speed
open_window
close_window
set_seat_position
set_seat_heating
set_light_mode
navigate_to
play_media
search_weather
search_traffic
search_poi
search_charging_stations
retrieve_vehicle_manual
```

### 5.4 工具注册结构

每个工具采用统一元数据：

```json
{
  "name": "open_window",
  "category": "vehicle_control",
  "risk_level": "medium",
  "permission": "cabin_control",
  "requires_local_gate": true,
  "requires_user_confirm_when_driving": true,
  "args_schema": {
    "type": "object",
    "properties": {
      "position": {
        "type": "string",
        "enum": ["driver", "passenger", "rear_left", "rear_right", "all"]
      },
      "percentage": {
        "type": "integer",
        "minimum": 0,
        "maximum": 100
      }
    },
    "required": ["position", "percentage"]
  }
}
```

工具必须拆成原子能力，不提供 `control_vehicle` 这类大而宽的接口。

### 5.5 工具返回格式

成功执行：

```json
{
  "request_id": "cmd_001",
  "tool": "set_hvac_temperature",
  "status": "success",
  "vehicle_state_delta": {
    "hvac.front.temperature_c": 24
  },
  "message_for_user": "空调已调到 24 度。"
}
```

拒绝执行：

```json
{
  "request_id": "cmd_002",
  "tool": "open_window",
  "status": "rejected",
  "reason_code": "DRIVING_CONFIRMATION_REQUIRED",
  "message_for_user": "当前车辆行驶中，打开车窗需要你再次确认。"
}
```

## 6. 本地安全网关

本地安全网关是控车链路中的最终裁判。它不负责自然语言理解，只判断结构化工具调用在当前车辆状态下是否允许执行。

### 6.1 网关输入

```json
{
  "request_id": "cmd_001",
  "source": "cloud_agent",
  "tool": "open_window",
  "args": {
    "position": "passenger",
    "percentage": 30
  },
  "risk_level": "medium",
  "conversation_context": {
    "user_confirmed": false,
    "driver_present": true
  }
}
```

### 6.2 裁决规则

网关检查五类规则：

```text
工具白名单：该工具是否允许被 Agent 调用
参数规则：参数类型、范围、枚举值、业务限制是否有效
车辆状态：车速、挡位、门锁、乘员、儿童锁、故障状态是否允许
交互规则：是否需要二次确认，确认是否超时，是否允许行驶中执行
执行保护：幂等、冷却时间、互斥命令、执行中取消和回滚
```

网关输出只允许三种裁决：

```text
allow       允许执行
confirm     需要用户二次确认
reject      拒绝执行
```

示例：

```json
{
  "decision": "confirm",
  "reason_code": "DRIVING_CONFIRMATION_REQUIRED",
  "message_for_user": "当前车辆行驶中，打开车窗需要你再次确认。"
}
```

### 6.3 风险分级

工具按风险分成四档：

```text
low       查询类，例如查询温度、胎压、天气、手册
medium    舒适座舱类，例如空调、媒体、座椅加热、车窗小幅开启
high      影响车身或驾驶注意力的动作，例如门锁、天窗、强提醒、复杂导航变更
blocked   MVP 不开放，例如动力系统、制动、转向、驾驶辅助、远程解锁
```

MVP 只开放 low 和部分 medium。high 能力可以进入策略表，但默认关闭。

## 7. 降级策略

系统预设网络不稳定是常态，提供三档降级：

```text
online_full
在线全功能：云端 ASR/TTS、Agent 编排、联网查询、RAG、控车裁决闭环全部可用。

local_basic
本地基础控车：云端不可用时，保留唤醒、少量固定命令、车辆状态查询、基础播报。

safe_failure
安全失败提示：语音或本地能力也不可用时，明确告诉用户当前无法完成，不静默卡住。
```

降级提示示例：

```text
当前网络不稳定，我只能处理空调、车窗、媒体等基础车控。
这个问题需要联网查询，网络恢复后我可以继续帮你。
当前车辆状态不允许执行这个操作。
```

## 8. RAG、联网问答与记忆画像

云端知识能力拆成实时联网查询和车辆知识 RAG 两条通路。

### 8.1 实时联网查询

实时联网查询负责高时效问题：

```text
天气
路况
附近 POI
充电站
新闻摘要
目的地营业状态
停车场信息
```

这类问题优先走垂直 API 或搜索服务，Agent 负责把结果压缩成适合车内播报的短答案。

### 8.2 车辆知识 RAG

车辆知识 RAG 负责相对稳定且需要依据的问题：

```text
车主手册
功能说明
故障灯解释
保养政策
售后服务说明
品牌 FAQ
```

处理链路：

```text
文档切分 → 混合检索 → 重排序 → 引用片段 → 模型生成 → 答案带来源
```

车辆知识问题不让模型裸答。MVP 可先用少量手册和 FAQ 文档验证召回准确性、回答依据和车型隔离。

### 8.3 回答策略

```text
高时效事实：调用联网 API，注明时间敏感性
车辆说明：调用 RAG，回答时引用来源
控车建议：先查询车辆状态，再给建议或工具计划
不确定问题：明确说不确定，并建议查看手册或联系售后
```

例如用户问“胎压报警是什么意思”，系统应先调用 `query_vehicle_state` 获取胎压，再调用 `retrieve_vehicle_manual` 检索胎压报警说明，最后生成回答和建议。

### 8.4 记忆与画像

记忆分三层：

```text
会话短期记忆
用于本轮对话里的指代和省略，比如“刚才那个充电站”“还是调低一点”。

用户长期偏好
用于相对稳定的习惯，比如常用空调温度、常用导航地址、喜欢的音乐类型、称呼、语言风格。

车辆/账号画像
用于车型配置、已开通服务、地区、能源类型、可用功能清单。
```

长期记忆必须是结构化、可解释、可删除的。MVP 只做少量显式偏好：

```json
{
  "preferred_temperature_c": 24,
  "preferred_music_style": "light_music",
  "home_location_alias": "家",
  "work_location_alias": "公司",
  "assistant_style": "concise"
}
```

隐私规则：

```text
短期上下文默认保留在会话内
长期偏好需要用户明确确认或由系统可解释地沉淀
敏感信息不进入模型 prompt，优先通过受控工具读取
用户可以查看、修改、删除长期偏好
```

## 9. 车端状态机与数字人反馈

车端对话运行时采用显式状态机。

### 9.1 状态集合

```text
idle              空闲
wake_detected     已唤醒
listening         聆听中
understanding     识别/理解中
planning          Agent 编排中
awaiting_confirm  等待用户确认
executing_tool    工具执行中
speaking          播报中
interrupted       被打断
degraded          降级中
local_basic_intent 本地基础意图处理中
failed            失败
```

典型链路：

```text
idle
→ wake_detected
→ listening
→ understanding
→ planning
→ executing_tool
→ speaking
→ idle
```

需要二次确认时：

```text
planning
→ awaiting_confirm
→ listening
→ executing_tool
```

网络异常时：

```text
planning
→ degraded
→ local_basic_intent
→ speaking
```

### 9.2 打断机制

用户在播报中说“停一下”“不用了”“换一个”“还是调到 25 度”，系统要能中断当前 TTS，并把新输入作为同一会话内的新事件处理。

打断分三类：

```text
cancel      取消当前任务，例如“不用了”
modify      修改参数，例如“还是调到 25 度”
follow_up   追问或延续，例如“那边有快充吗”
```

### 9.3 数字人反馈

数字人将系统状态自然地表现给用户：

```text
listening         轻微待命/聆听表情，显示语音波形或字幕
understanding     简短等待反馈，例如“我看看”
planning          可显示思考态，但不宜过长
awaiting_confirm  明确确认提示，例如“行驶中开窗需要确认，要继续吗？”
executing_tool    执行动作反馈，例如“正在调节空调”
speaking          口型同步、字幕同步
degraded          降级提示，例如“当前网络不稳定，只支持基础车控”
failed            明确失败原因和下一步建议
```

车内播报遵循短句、先结论、少解释：

```text
空调已调到 24 度。
当前行驶中，打开车窗需要确认。要继续吗？
最近的快充站在 2.3 公里外，有 4 个空闲桩。
胎压报警通常表示某个轮胎胎压异常，我查到当前左后轮偏低，建议尽快检查。
网络不稳定，我现在无法查询天气，但可以继续帮你控制空调和媒体。
```

## 10. 安全审计与可观测性

每一次控车尝试都记录完整链路：

```text
用户原始表达
ASR/文本识别结果
Agent 解析出的意图
候选工具调用
安全网关裁决
车辆执行结果
数字人播报内容
模型版本、工具版本、策略版本
```

关键指标至少包括：

```text
ASR 首包时延
LLM 首 token 时延
TTS 首音频时延
工具调用成功率
安全网关拒绝率
安全网关确认率
车辆执行成功率
降级命中率
打断成功率
RAG 命中率
答非所问率
端到端任务完成率
```

这些指标用于把“体验不好”拆成可定位问题，而不是只保留主观反馈。

## 11. 测试验收标准

MVP 验收按链路分层。

### 11.1 意图识别测试

```text
把空调调到 24 度 → vehicle_control
我有点冷 → vehicle_control / comfort_adjustment
刚才那个充电站远吗 → online_qa + context_reference
胎压报警是什么意思 → manual_qa + vehicle_query
讲个笑话 → chat
```

### 11.2 安全网关测试

```text
行驶中打开车窗 → confirm
参数越界：空调调到 5 度 → reject
未知工具：启动车辆 → reject
重复命令：连续开窗 → 幂等或冷却
网络异常下复杂联网任务 → 降级提示
```

### 11.3 工具执行测试

每个车辆工具验证：

```text
schema 校验
正常执行
参数边界
执行失败回执
状态变更回读
审计日志完整
```

### 11.4 RAG/联网问答测试

```text
答案是否来自正确车型文档
是否引用或记录来源片段
不知道时是否明确拒答
是否把长结果压缩成车内可听的短答案
联网结果是否标识时效性
```

### 11.5 体验测试

```text
首响是否足够快
播报是否过长
用户打断是否生效
失败原因是否明确
数字人状态是否和系统状态一致
```

MVP 成功标准不是“能聊天”，而是系统能正确识别用户意图，将控车能力转成结构化工具调用，由本地安全网关允许、确认或拒绝，执行模拟车辆能力并返回回执，在失败、拒绝和网络异常时给出明确反馈，并对车辆知识问题给出有来源依据的回答。

## 12. 阶段实施路线

### 12.1 第一阶段：MVP 闭环

目标是跑通端到端能力。允许用文本模拟语音、模拟车辆能力、模拟部分联网查询，但必须具备：

- Agent 结构化输出
- 本地安全网关裁决
- 工具执行回执
- 数字人反馈状态
- 基础 RAG 问答
- 基础降级提示

### 12.2 第二阶段：生产化增强

补齐真实 ASR/TTS、真实车辆能力适配、审计日志、策略版本、灰度发布、异常回放、基础可观测性和更完整的 RAG 知识库。

### 12.3 第三阶段：量产扩展

接入多步骤任务、长期偏好、更多座舱服务、充电/维保/出行生态，以及更细的安全策略和合规流程。

## 13. 后续实施计划入口

本设计文档批准后，下一步应进入实施计划阶段。实施计划应按模块拆分为：

```text
项目骨架与配置
工具 schema 与车辆能力模拟器
安全网关规则引擎
Agent 编排器
RAG/联网问答适配
车端状态机
数字人反馈模拟层
端到端验收用例
```

每个模块都应有清晰接口、单元测试和端到端验收场景。
