# Computer Use Agent 基于 DeepAgents 的重写方案

## 现有系统分析

### 当前架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                  Current Computer Use Agent                  │
│                                                               │
│  ┌──────────────┐    ┌──────────────┐    ┌───────────────┐  │
│  │   Guideline  │    │   Planner    │    │     Actor     │  │
│  │    Graph     │───▶│ TeachMode/   │───▶│ OAI-Operator │  │
│  │  (Pre-def)   │    │  FlowLogic   │    │ Claude-CUA   │  │
│  └──────────────┘    └──────────────┘    └───────────────┘  │
│         │                    │                     │          │
│         │                    │                     │          │
│         ▼                    ▼                     ▼          │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           FlowProcessor (State Management)           │   │
│  └──────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────┘
```

### 核心组件

1. **Graph (Guideline)** - 预定义工作流
   - 多个 nodes (milestones)
   - 每个 milestone 包含多个 steps
   - 节点类型：computer_use, FLOW_CONTROL, FUNCTIONAL, TOOL, MCP

2. **Planner** - 选择和调整步骤
   - 输入：graph, query, screenshot, history, RAG
   - 输出：选择的操作步骤 + Observation/Reasoning/Action
   - 模型：TeachModePlanner, FlowLogicPlanner

3. **Actor** - 执行具体操作
   - 输入：planner 输出 + screenshot
   - 输出：具体动作 (CLICK, TYPE, SCROLL, etc.)
   - 模型：oai-operator, claude-computer-use, uia-ocr-llm

4. **FlowProcessor** - 状态管理
   - 跟踪当前 node
   - 管理 node 状态
   - 处理节点转换

### 主要限制

1. **强依赖预定义 Graph**
   - 必须预先定义详细流程
   - 缺乏动态适应能力
   - 难以处理未预见情况

2. **简单的历史管理**
   - 仅用 list 存储历史
   - 无自动总结机制
   - 易上下文溢出

3. **有限的规划能力**
   - 只能选择预定义步骤
   - 无动态任务分解
   - 缺乏自主规划

4. **缺少错误恢复**
   - 无明显的错误处理
   - 难以从失败恢复

---

## 方案 1：渐进式迁移 - 保留 Graph，增强中间件

### 核心思路

保留现有的 Graph guideline 机制，但使用 DeepAgents 的中间件系统增强规划、执行和历史管理能力。

**核心理念**：
- 🎯 **保守升级**：Graph 继续作为工作流的主要引导结构
- 🔧 **能力增强**：利用 DeepAgents 中间件提升规划、执行、历史管理能力
- 🛡️ **风险控制**：最小化迁移风险，保护现有投资
- 🔄 **渐进演进**：为未来向更自主的方案演进打基础

### 现有系统与 DeepAgents 的能力差距分析

#### 当前系统的主要限制

您的现有系统虽然功能完整，但在以下方面存在明显差距：

| 能力维度 | 现有系统 | DeepAgents | 差距影响 |
|---------|---------|-----------|---------|
| **框架集成** | 自建系统，独立实现 | 基于 LangChain/LangGraph | 无法利用 LangChain 生态 |
| **流式传输** | ❌ 不支持 | ✅ 原生支持 streaming | 用户体验差，无法实时反馈 |
| **历史管理** | 简单 list，手动管理 | 自动总结 + offloading | 易溢出，消耗大量 tokens |
| **工具调用** | 硬编码，紧耦合 | LangChain Tools 标准 | 难以扩展新工具 |
| **可观测性** | 基础日志 | LangSmith 集成 | 难以调试和优化 |
| **状态管理** | 简单变量存储 | Checkpointer + Backend | 无法断点续传 |
| **并发控制** | 单线程执行 | 异步支持 | 性能受限 |
| **提示优化** | 手动管理 | Prompt Caching | Token 成本高 |
| **错误处理** | 基础 try-catch | 重试 + 降级 + 恢复 | 鲁棒性不足 |
| **多模态** | 手动 base64 | 原生 multimodal | 实现复杂 |

#### DeepAgents 带来的核心优化

##### 1. LangChain 生态集成 🔗

**现有系统的问题**：
```python
# 当前：每个组件独立实现，无法复用
class TeachModePlanner:
    def plan(self, graph, screenshot, history, query):
        # 手动拼接提示词
        prompt = f"Task: {query}\nGraph: {graph}\nHistory: {history}"

        # 手动调用 API
        response = openai.chat.completions.create(...)

        # 手动解析结果
        plan = self._parse_response(response)
        return plan
```

**DeepAgents 的优势**：
```python
# DeepAgents：自动集成 LangChain 生态
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI
from langchain_core.tools import StructuredTool
from langchain_core.prompts import ChatPromptTemplate

# 1. 自动工具转换
@StructuredTool.from_function
def click(x: int, y: int):
    """Click at screen coordinates"""
    pyautogui.click(x, y)

# 2. 自动提示词模板
prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an automation agent..."),
    ("human", "{input}")
])

# 3. 自动链式调用（LCEL）
chain = prompt | llm | output_parser

# 4. 自动支持所有 LangChain 特性
# - Streaming
# - Callbacks
# - Caching
# - Tracing (LangSmith)
# - Retries
# - Fallbacks
```

**具体优化点**：

**A. 工具标准化**
```python
# 现有系统：工具调用不标准
def execute_action(action_dict):
    action_type = action_dict['action']
    if action_type == 'CLICK':
        x = action_dict['position'][0]
        y = action_dict['position'][1]
        pyautogui.click(x, y)
    elif action_type == 'TYPE':
        text = action_dict['value']
        pyautogui.write(text)
    # ... 需要为每个操作写 if-else

# DeepAgents：自动使用 LangChain Tools
from langchain_core.tools import StructuredTool

tools = [
    StructuredTool.from_function(
        name="click",
        func=lambda x, y: pyautogui.click(x, y),
        description="Click at screen coordinates"
    ),
    StructuredTool.from_function(
        name="type_text",
        func=lambda text: pyautogui.write(text),
        description="Type text"
    )
]

# Agent 自动选择和调用工具
agent = create_deep_agent(tools=tools)
```

**B. 多模型支持**
```python
# 现有系统：切换模型需要修改代码
if actor_model == "oai-operator":
    client = OpenAI(api_key=...)
elif actor_model == "claude-cua":
    client = Anthropic(api_key=...)

# DeepAgents：统一接口，自动适配
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-5-20250929"  # 或
    # model="openai:gpt-4-turbo"
    # model="google:gemini-2.0-flash"
    # 无需修改其他代码
)
```

##### 2. 流式传输支持 🌊

**现有系统的问题**：
```python
# 当前：必须等待完整响应
result = agent.invoke({"messages": [...]})
# 用户需要等待 10-30 秒才能看到结果
print(result)
```

**DeepAgents 流式传输**：
```python
# 方案 A：流式输出 Token
async for chunk in agent.astream({"messages": [...]}):
    if "content" in chunk:
        print(chunk["content"], end="", flush=True)
        # 实时显示 Agent 的思考过程

# 方案 B：流式事件（推荐用于 GUI Agent）
async for event in agent.astream_events({"messages": [...]}, version="v2"):
    if event["event"] == "on_chat_model_stream":
        # Agent 正在思考
        content = event["data"]["chunk"].content
        print(f"💭 {content}", end="")

    elif event["event"] == "on_tool_start":
        # Agent 开始调用工具
        tool_name = event["name"]
        tool_input = event["data"]["input"]
        print(f"\n🔧 Calling tool: {tool_name}({tool_input})")

    elif event["event"] == "on_tool_end":
        # 工具执行完成
        output = event["data"]["output"]
        print(f"✅ Tool result: {output}")
```

**实际应用示例**：
```python
class StreamingComputerUseAgent:
    """支持流式输出的 Computer Use Agent"""

    def __init__(self):
        self.agent = create_computer_use_agent(...)

    async def execute_with_streaming(self, task: str):
        """流式执行任务，实时反馈给用户"""

        print(f"🎯 Task: {task}\n")

        async for event in self.agent.astream_events(
            {"messages": [{"role": "user", "content": task}]},
            version="v2"
        ):
            # 1. 显示 Agent 规划思考
            if event["event"] == "on_chat_model_stream":
                content = event["data"]["chunk"].content
                if content:
                    print(content, end="", flush=True)

            # 2. 显示 Todo 创建
            elif event["event"] == "on_tool_start":
                if event["name"] == "write_todos":
                    print("\n\n📋 Creating task plan...")

            elif event["event"] == "on_tool_end":
                if event["name"] == "write_todos":
                    todos = event["data"]["output"]
                    print(f"\n✅ Plan created:")
                    for i, todo in enumerate(todos, 1):
                        print(f"  {i}. [ ] {todo}")

            # 3. 显示 Computer Use 操作
            elif event["event"] == "on_tool_start":
                if event["name"] == "click":
                    args = event["data"]["input"]
                    print(f"\n🖱️  Clicking at ({args['x']}, {args['y']})")

                elif event["name"] == "type_text":
                    text = event["data"]["input"]["text"]
                    print(f"\n⌨️  Typing: {text}")

                elif event["name"] == "screenshot":
                    print(f"\n📸 Taking screenshot...")

            # 4. 显示验证过程
            elif event["event"] == "on_chat_model_stream":
                # Agent 分析截图
                if "verify" in content.lower() or "check" in content.lower():
                    print(f"\n🔍 Verifying result...")

# 使用示例
agent = StreamingComputerUseAgent()
await agent.execute_with_streaming(
    "Create a PowerPoint presentation with fly wheel transition"
)

# 输出效果：
# 🎯 Task: Create a PowerPoint presentation with fly wheel transition
#
# 💭 I need to create a PowerPoint presentation with a fly wheel transition.
# Let me break this down into steps...
#
# 📋 Creating task plan...
# ✅ Plan created:
#   1. [ ] Open PowerPoint application
#   2. [ ] Create new blank presentation
#   3. [ ] Add title to first slide
#   ...
#
# 💭 Starting with Todo 1: Open PowerPoint...
# 🖱️  Clicking at (30, 690)
# ✅ Tool result: Clicked at (30, 690)
#
# 📸 Taking screenshot...
# 🔍 Verifying result...
# 💭 Good! Start menu opened. Now typing PowerPoint...
# ⌨️  Typing: PowerPoint
# ...
```

**流式传输的优势**：
- ✅ **实时反馈**：用户立即看到 Agent 的思考和行动
- ✅ **更好的 UX**：不再是"黑盒"等待，用户知道发生了什么
- ✅ **早期中断**：发现问题可以立即停止，不浪费时间
- ✅ **进度可视化**：可以实现进度条、状态更新等

##### 3. 自动历史管理与 Token 优化 💾

**现有系统的问题**：
```python
# 当前：手动管理历史，容易溢出
action_history = []  # 简单 list

for step in steps:
    action = actor.act(...)
    action_history.append(action)  # 无限增长

    # 手动检查大小（经常忘记）
    if len(action_history) > 100:
        action_history = action_history[-50:]  # 粗暴截断
```

**DeepAgents 自动管理**：
```python
# 自动总结 + Offloading + Prompt Caching
agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-5-20250929",
    middleware=[
        # 1. 自动总结历史
        SummarizationMiddleware(
            trigger_tokens=50000,  # 达到 50k tokens 自动触发
            keep_last_n=10,        # 保留最近 10 轮详细对话
            summarization_model="anthropic:claude-haiku-3-5"  # 用便宜模型总结
        ),

        # 2. 自动 offload 大文件（如截图）
        FilesystemMiddleware(
            offload_threshold=10000  # 超过 10k tokens 自动保存到文件
        ),
    ],
    # 3. 自动启用 Anthropic Prompt Caching
    # 系统提示自动缓存，减少 90% token 成本
)

# 完全自动，无需手动管理
```

**Token 成本对比**：
```
任务：创建 PowerPoint 演示文稿（7 个步骤）

现有系统：
- 每步传递完整历史
- 7 个截图每次都重新编码传输
- 无 prompt caching
总成本：~500k tokens × $3/M = $1.50

DeepAgents：
- 步骤 1-3：详细历史 (15k tokens/step)
- 步骤 4：自动总结 (50k → 8k)
- 步骤 5-7：使用总结版 (8k + 新的 15k)
- 截图自动 offload（15k → 0.5k 引用）
- Prompt caching：系统提示缓存（10k → 1k）
总成本：~120k tokens × $3/M = $0.36

节省：76% 成本
```

##### 4. 状态持久化与断点续传 💾

**现有系统的问题**：
```python
# 当前：程序崩溃 = 从头开始
try:
    for step in all_steps:
        execute_step(step)
except Exception as e:
    # 已完成的工作全部丢失
    print("Failed, please restart from beginning")
```

**DeepAgents Checkpointer**：
```python
from langgraph.checkpoint.memory import MemorySaver

agent = create_deep_agent(
    checkpointer=MemorySaver(),  # 或 SqliteSaver() 持久化到磁盘
    ...
)

# 执行任务
config = {"configurable": {"thread_id": "task_001"}}
try:
    result = agent.invoke({"messages": [...]}, config=config)
except KeyboardInterrupt:
    print("Interrupted! Progress saved.")

# 稍后恢复
print("Resuming from last checkpoint...")
result = agent.invoke(
    {"messages": [{"role": "user", "content": "continue"}]},
    config=config  # 相同的 thread_id 自动恢复
)
# Agent 从中断的地方继续执行
```

**实际应用**：
```python
class RobustComputerUseAgent:
    """支持断点续传的 Agent"""

    def __init__(self):
        # 使用 SQLite 持久化
        from langgraph.checkpoint.sqlite import SqliteSaver

        self.agent = create_deep_agent(
            checkpointer=SqliteSaver("checkpoints.db"),
            ...
        )

    def execute_with_resume(self, task: str, task_id: str):
        """支持断点续传的执行"""
        config = {"configurable": {"thread_id": task_id}}

        # 检查是否有之前的 checkpoint
        checkpoints = self.agent.get_state_history(config)
        if checkpoints:
            print(f"✅ Found previous checkpoint, resuming...")
            # 自动从上次位置继续

        try:
            result = self.agent.invoke(
                {"messages": [{"role": "user", "content": task}]},
                config=config
            )
            return result

        except KeyboardInterrupt:
            print("\n⏸️  Task paused. Run again to resume.")
            return None

        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("Progress saved. You can retry from last checkpoint.")
            return None

# 使用示例
agent = RobustComputerUseAgent()

# 第一次运行（假设在步骤 3 时 Ctrl+C）
agent.execute_with_resume(
    "Create a 50-slide PowerPoint presentation",
    task_id="ppt_task_001"
)
# Output:
# 📋 Creating 50 todos...
# ✅ Todo 1 completed
# ✅ Todo 2 completed
# ✅ Todo 3 completed (in progress)
# ^C
# ⏸️  Task paused. Run again to resume.

# 第二次运行（从步骤 3 继续）
agent.execute_with_resume(
    "Continue",  # 甚至不需要重复任务描述
    task_id="ppt_task_001"  # 相同 ID 自动恢复
)
# Output:
# ✅ Found previous checkpoint, resuming...
# 🔄 Continuing Todo 3...
# ✅ Todo 3 completed
# ✅ Todo 4 completed
# ...
```

##### 5. LangSmith 可观测性 🔍

**现有系统的问题**：
```python
# 当前：基础日志，难以调试
logger.info(f"Planning: {plan}")
logger.info(f"Action: {action}")
# 出问题时需要翻大量日志
```

**DeepAgents + LangSmith**：
```python
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "ls_..."

agent = create_deep_agent(...)

# 自动记录所有信息到 LangSmith
result = agent.invoke({"messages": [...]})

# LangSmith UI 自动显示：
# ✅ 完整的调用链
# ✅ 每个 LLM 调用的输入/输出
# ✅ Token 使用详情
# ✅ 工具调用参数和结果
# ✅ 截图内容（多模态）
# ✅ 错误堆栈
# ✅ 性能指标（延迟、吞吐量）
```

**LangSmith 功能**：
- 🔍 **Trace 可视化**：看到完整的执行流程图
- 📊 **性能分析**：哪个步骤最慢，哪个最贵
- 🐛 **调试工具**：Playground 重放失败的调用
- 📈 **数据分析**：成功率、平均 token 数、错误分布
- 🔄 **A/B 测试**：对比不同提示词/模型的效果

##### 6. 异步并发支持 ⚡

**现有系统的问题**：
```python
# 当前：串行执行，慢
screenshot1 = capture_screenshot()  # 500ms
analysis = vlm_analyze(screenshot1)  # 2000ms
action = decide_action(analysis)     # 1500ms
# 总时间：4000ms
```

**DeepAgents 异步优化**：
```python
import asyncio

# 并发执行多个任务
async def parallel_execution():
    # 同时执行多个 todos
    todos = [
        "Check if PowerPoint is installed",
        "Check if Python is installed",
        "Check disk space"
    ]

    # 并发执行所有检查
    tasks = [agent.ainvoke({"messages": [{"role": "user", "content": todo}]})
             for todo in todos]

    results = await asyncio.gather(*tasks)
    # 时间：max(task_times) 而不是 sum(task_times)

# 现有系统：3 个任务 × 2秒 = 6秒
# DeepAgents：max(2秒, 2秒, 2秒) = 2秒
```

##### 7. 多模态原生支持 🎨

**现有系统的问题**：
```python
# 手动 base64 编码
import base64
with open("screenshot.png", "rb") as f:
    img_base64 = base64.b64encode(f.read()).decode()

# 手动构建消息
message = {
    "role": "user",
    "content": [
        {"type": "text", "text": "What do you see?"},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_base64}"}}
    ]
}
```

**DeepAgents 原生支持**：
```python
from langchain_core.messages import HumanMessage

# 方法 1：直接传路径（自动处理）
message = HumanMessage(
    content=[
        {"type": "text", "text": "What do you see?"},
        {"type": "image_path", "path": "screenshot.png"}  # 自动编码
    ]
)

# 方法 2：使用辅助函数
from langchain_core.messages import image_message

message = image_message(
    "screenshot.png",
    text="What do you see?"
)

# 完全不需要手动处理 base64
```

#### 迁移后的具体收益

采用方案 1 迁移到 DeepAgents 后，您将获得：

**短期收益（1-2 月）**：
- ✅ Token 成本降低 60-80%（自动总结 + prompt caching）
- ✅ 流式输出，用户体验提升显著
- ✅ 断点续传，不怕中断
- ✅ 标准化工具调用，代码更清晰

**中期收益（3-6 月）**：
- ✅ LangSmith 可观测性，调试效率提升 10倍
- ✅ 异步支持，性能提升 2-5倍
- ✅ 轻松集成 LangChain 生态（RAG、Memory、Agents）
- ✅ 支持更多模型（OpenAI、Google、Anthropic 等）

**长期收益（6+ 月）**：
- ✅ 社区支持，持续获得新特性
- ✅ 代码维护成本降低（不需要自己实现底层功能）
- ✅ 更容易招募开发者（LangChain 是标准技能）
- ✅ 为完全自主 Agent（方案 2）打下基础

### 详细架构设计

#### 1. 整体架构对比

**迁移前（现有系统）**：
```
┌─────────────────────────────────────────────────────────────┐
│                   Current System                             │
│                                                               │
│  User Task                                                    │
│     │                                                         │
│     ▼                                                         │
│  ┌──────────────┐                                            │
│  │ FlowProcessor│◀─────── Graph (JSON)                       │
│  └──────┬───────┘                                            │
│         │                                                     │
│         ▼                                                     │
│  ┌──────────────┐                                            │
│  │   Planner    │ (TeachMode/FlowLogic)                      │
│  │              │ - 输入: graph节点, screenshot, history list │
│  └──────┬───────┘                                            │
│         │                                                     │
│         ▼                                                     │
│  ┌──────────────┐                                            │
│  │    Actor     │ (OAI-Operator/Claude-CUA)                  │
│  │              │ - 输入: planner输出, screenshot             │
│  └──────┬───────┘                                            │
│         │                                                     │
│         ▼                                                     │
│  Execute Action → Update History List                        │
│                                                               │
│  问题:                                                        │                              │
│  ❌ 缺乏动态任务分解能力                                      │
│  ❌ 工具调用缺乏标准化                                        │
└───────────────────────────────────────────────────────────────┘
```

**迁移后（方案1）**：
```
┌──────────────────────────────────────────────────────────────────┐
│                    Enhanced System (方案1)                       │
│                                                                   │
│  User Task                                                        │
│     │                                                             │
│     ▼                                                             │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │            DeepAgent (LangGraph + Middleware)            │    │
│  │                                                           │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  GraphGuidedPlanningMiddleware                   │   │    │
│  │  │  - 从FlowProcessor读取当前节点                   │   │    │
│  │  │  - 注入graph context到系统提示                   │   │    │
│  │  │  - 提供workflow summary                          │   │    │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                    ↓                                      │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  TodoListMiddleware (DeepAgents内置)            │   │    │
│  │  │  - Agent自主创建todo列表                         │   │    │
│  │  │  - 追踪任务进度                                  │   │    │
│  │  │  - 动态调整计划                                  │   │    │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                    ↓                                      │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  ComputerUseToolsMiddleware                      │   │    │
│  │  │  - 提供标准化Computer Use工具                    │   │    │
│  │  │  - click, type, scroll, screenshot, wait         │   │    │
│  │  │  - 集成现有Actor (OAI-Operator等)                │   │     │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                    ↓                                      │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  ScreenshotContextMiddleware                     │   │    │
│  │  │  - 自动注入最新截图到对话                        │   │    │
│  │  │  - 优化图像传输                                  │   │    │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                    ↓                                      │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  FilesystemMiddleware (DeepAgents内置)          │   │    │
│  │  │  - 自动offload大文件                             │   │    │
│  │  │  - 存储截图、日志等                              │   │    │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                    ↓                                      │    │
│  │  ┌──────────────────────────────────────────────────┐   │    │
│  │  │  SummarizationMiddleware (DeepAgents内置)       │   │    │
│  │  │  - 自动总结历史对话                              │   │    │
│  │  │  - 触发条件: 50k tokens / 每10轮对话             │   │    │
│  │  │  - 保留最近N轮详细历史                           │   │    │
│  │  └──────────────────────────────────────────────────┘   │    │
│  │                                                           │    │
│  │  Backend: CompositeBackend                               │    │
│  │  ├─ /guideline/ → StoreBackend (持久化)                  │    │
│  │  ├─ /history/ → StoreBackend (持久化)                    │    │
│  │  └─ default → StateBackend (临时文件)                    │    │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                   │
│  优势:                                                            │
│  ✅ 自动历史管理，不再溢出                                        │
│  ✅ 动态任务分解 (TodoList)                                      │
│  ✅ 标准化工具抽象                                               │
│  ✅ 保留Graph引导                                                │
└───────────────────────────────────────────────────────────────────┘
```

#### 2. 核心组件详解

##### 2.1 GraphGuidedPlanningMiddleware

**职责**：将 Graph guideline 作为上下文注入到 Agent 的规划过程中

**工作流程**：
1. 从 `FlowProcessor` 获取当前活跃节点信息
2. 提取当前 milestone 的 steps 和 description
3. 生成整体工作流进度摘要（已完成/当前/待完成节点）
4. 将这些信息注入到系统提示中
5. Agent 在规划时会参考这些信息，但不强制遵循

**关键特性**：
- 📋 **上下文注入**：Graph 信息作为参考，非硬约束
- 🔄 **动态更新**：每次模型调用时重新获取最新节点状态
- 🎯 **结构化指导**：提供清晰的 milestone 目标和建议步骤
- 🤖 **Agent 自主权**：Agent 可以根据实际屏幕状态调整

**数据流**：
```
FlowProcessor.get_active_node_details()
    ↓
提取: node_id, node_dict, node_state
    ↓
构建: steps_info + workflow_summary
    ↓
注入到: system_prompt
    ↓
Agent 接收增强的上下文
```

##### 2.2 TodoListMiddleware

**职责**：提供动态任务规划和进度追踪能力（DeepAgents 内置）

**工作流程**：
1. Agent 使用 `write_todos` 工具创建任务列表
2. 将 Graph 中的 milestone steps 转换为 todos
3. Agent 可以动态添加、修改、完成 todos
4. 自动追踪任务进度

**关键特性**：
- ✍️ **动态规划**：Agent 可以根据情况调整任务
- 📊 **进度可视**：清晰展示已完成/进行中/待完成任务
- 🔄 **灵活调整**：遇到问题时可以重新规划
- 💾 **持久化存储**：todos 存储在 Backend 中

**与 Graph 的关系**：
```
Graph Steps (静态建议)
    ↓
GraphGuidedPlanning 注入上下文
    ↓
Agent 参考后创建 Todos (动态任务)
    ↓
执行 Todos，根据实际情况调整
```

##### 2.3 ComputerUseToolsMiddleware

**职责**：提供标准化的 Computer Use 工具

**工作流程**：
1. 初始化时根据 `actor_model` 加载对应的 Actor
2. 定义标准工具：click, type, scroll, screenshot, wait
3. 工具被 Agent 调用时，委托给底层 Actor 执行
4. 返回执行结果

**关键特性**：
- 🛠️ **标准化接口**：统一的工具定义和调用方式
- 🔌 **可插拔 Actor**：支持 OAI-Operator, Claude-CUA 等多种 Actor
- 📝 **工具描述**：每个工具有清晰的参数和用途说明
- 🎯 **精确控制**：支持坐标点击、文本输入、滚动等操作

**工具列表**：
| 工具名 | 参数 | 功能 |
|--------|------|------|
| `click` | x, y, button | 点击屏幕坐标 |
| `type_text` | text | 在光标位置输入文本 |
| `scroll` | direction, amount | 滚动屏幕 |
| `screenshot` | - | 截取屏幕 |
| `wait` | seconds | 等待指定时间 |

##### 2.4 ScreenshotContextMiddleware

**职责**：自动将屏幕截图注入到对话上下文

**工作流程**：
1. 每次模型调用前，通过 `screenshot_provider` 获取最新截图
2. 将截图编码为 base64
3. 构建包含图像的消息
4. 插入到对话历史中

**关键特性**：
- 📸 **自动注入**：无需手动管理截图传递
- 🔄 **实时更新**：每次调用都获取最新屏幕状态
- 💾 **缓存优化**：可以添加哈希检测避免重复传输
- 🎨 **多模态支持**：利用 Claude/GPT-4V 的视觉能力

##### 2.5 FilesystemMiddleware + SummarizationMiddleware

**FilesystemMiddleware 职责**：管理文件系统交互和大文件 offloading

**SummarizationMiddleware 职责**：自动总结历史对话，防止上下文溢出

**工作流程**：
1. **FilesystemMiddleware**：
   - 检测工具结果大小
   - 如果超过阈值（如 10k tokens），自动保存到文件
   - 在对话中只保留文件路径引用
   - Agent 需要时可以读取文件

2. **SummarizationMiddleware**：
   - 监控对话长度（token 数或消息数）
   - 达到触发条件时（如 50k tokens）自动总结
   - 保留最近 N 轮详细历史
   - 将较早的历史压缩为摘要

**关键特性**：
- 💾 **自动 offload**：大文件不占用上下文
- 📊 **智能总结**：保留关键信息，压缩细节
- ⚙️ **可配置**：trigger/keep 参数可调
- 🔄 **透明管理**：对 Agent 透明，无需特殊处理

#### 3. 完整执行流程图

```mermaid
flowchart TD
    Start([用户输入任务]) --> Init[初始化 DeepAgent]

    Init --> FP[FlowProcessor 获取当前节点]
    FP --> |node_id, node_dict| GP[GraphGuidedPlanningMiddleware]

    GP --> BuildContext[构建 Graph Context]
    BuildContext --> |steps_info| InjectPrompt[注入到 System Prompt]
    BuildContext --> |workflow_summary| InjectPrompt

    InjectPrompt --> Agent{Agent 规划}

    Agent --> UseTodo[调用 write_todos 工具]
    UseTodo --> CreateTodos[创建任务列表]
    CreateTodos --> |参考 graph steps| TodoList[(Todo List)]

    TodoList --> NextTodo{有待完成 Todo?}
    NextTodo --> |否| Complete([任务完成])
    NextTodo --> |是| MarkInProgress[标记 Todo 为进行中]

    MarkInProgress --> GetScreenshot[ScreenshotContextMiddleware<br/>获取最新截图]
    GetScreenshot --> InjectImage[注入截图到对话]

    InjectImage --> AgentDecide{Agent 决策下一步}

    AgentDecide --> |需要分析屏幕| AnalyzeScreen[分析屏幕元素位置]
    AgentDecide --> |执行操作| SelectTool[选择 Computer Use 工具]

    AnalyzeScreen --> SelectTool

    SelectTool --> |click/type/scroll/wait| CallTool[调用工具]
    CallTool --> Actor[ComputerUseToolsMiddleware<br/>委托给 Actor 执行]
    Actor --> |pyautogui/OAI-Operator| Execute[执行实际操作]

    Execute --> CheckResult{操作成功?}
    CheckResult --> |失败| Retry{重试次数 < 3?}
    Retry --> |是| GetScreenshot
    Retry --> |否| MarkFailed[标记 Todo 失败]
    MarkFailed --> AgentReplan[Agent 重新规划]
    AgentReplan --> UseTodo

    CheckResult --> |成功| TakeVerifyScreenshot[截图验证]
    TakeVerifyScreenshot --> VerifySuccess{验证成功?}

    VerifySuccess --> |否| Retry
    VerifySuccess --> |是| MarkComplete[标记 Todo 完成]

    MarkComplete --> SaveHistory[保存到历史]
    SaveHistory --> CheckHistorySize{历史大小 > 50k tokens?}

    CheckHistorySize --> |是| Summarize[SummarizationMiddleware<br/>自动总结历史]
    CheckHistorySize --> |否| NextTodo
    Summarize --> |保留最近10轮| CompressHistory[(压缩历史)]
    CompressHistory --> NextTodo

    style Start fill:#e1f5e1
    style Complete fill:#e1f5e1
    style Agent fill:#fff4e1
    style AgentDecide fill:#fff4e1
    style Summarize fill:#e1e5f5
    style TodoList fill:#f5e1e1
    style Execute fill:#ffe1f5
```

#### 4. 关键交互时序图

下面展示一个完整的执行周期，从用户输入到完成一个 Todo 的详细时序：

```mermaid
sequenceDiagram
    participant User
    participant DeepAgent
    participant GraphMiddleware
    participant FlowProcessor
    participant TodoMiddleware
    participant ScreenshotMiddleware
    participant ComputerUseMiddleware
    participant Actor
    participant SummarizationMiddleware

    User->>DeepAgent: 输入任务 "Create PowerPoint with fly wheel"

    rect rgb(240, 248, 255)
        Note over DeepAgent,FlowProcessor: 阶段 1: 规划准备
        DeepAgent->>GraphMiddleware: wrap_model_call (准备规划)
        GraphMiddleware->>FlowProcessor: get_active_node_details()
        FlowProcessor-->>GraphMiddleware: node_id, node_dict, node_state
        GraphMiddleware->>GraphMiddleware: 构建 graph context
        GraphMiddleware-->>DeepAgent: 增强 system_prompt
    end

    rect rgb(255, 250, 240)
        Note over DeepAgent,TodoMiddleware: 阶段 2: 创建任务列表
        DeepAgent->>DeepAgent: 分析任务 + graph guideline
        DeepAgent->>TodoMiddleware: 调用 write_todos 工具
        TodoMiddleware->>TodoMiddleware: 创建 Todo List
        TodoMiddleware-->>DeepAgent: Todos 已创建
        DeepAgent-->>User: 显示任务计划
    end

    loop 对每个 Todo
        rect rgb(240, 255, 240)
            Note over DeepAgent,ScreenshotMiddleware: 阶段 3: 获取当前状态
            DeepAgent->>ScreenshotMiddleware: wrap_model_call (执行前)
            ScreenshotMiddleware->>ScreenshotMiddleware: 获取最新截图
            ScreenshotMiddleware->>ScreenshotMiddleware: 编码为 base64
            ScreenshotMiddleware-->>DeepAgent: 注入截图到对话
        end

        rect rgb(255, 240, 245)
            Note over DeepAgent,Actor: 阶段 4: 分析与执行
            DeepAgent->>DeepAgent: 分析屏幕，决策操作
            DeepAgent->>ComputerUseMiddleware: 调用工具 (e.g., click)
            ComputerUseMiddleware->>Actor: 委托执行
            Actor->>Actor: pyautogui.click(x, y)
            Actor-->>ComputerUseMiddleware: 执行结果
            ComputerUseMiddleware-->>DeepAgent: 工具返回结果
        end

        rect rgb(245, 245, 255)
            Note over DeepAgent,ScreenshotMiddleware: 阶段 5: 验证结果
            DeepAgent->>ScreenshotMiddleware: 请求新截图验证
            ScreenshotMiddleware-->>DeepAgent: 新截图
            DeepAgent->>DeepAgent: 验证操作是否成功

            alt 成功
                DeepAgent->>TodoMiddleware: 标记 Todo 完成
                TodoMiddleware-->>User: 更新进度显示
            else 失败
                DeepAgent->>DeepAgent: 重新规划或重试
            end
        end
    end

    rect rgb(255, 245, 245)
        Note over DeepAgent,SummarizationMiddleware: 阶段 6: 历史管理
        DeepAgent->>SummarizationMiddleware: 检查历史大小

        alt 历史 > 50k tokens
            SummarizationMiddleware->>SummarizationMiddleware: 自动总结历史
            SummarizationMiddleware->>SummarizationMiddleware: 保留最近 10 轮
            SummarizationMiddleware-->>DeepAgent: 压缩后的历史
        else 历史 < 50k tokens
            SummarizationMiddleware-->>DeepAgent: 保持原样
        end
    end

    DeepAgent-->>User: 任务完成报告
```

#### 5. 数据流详细示例

让我们通过一个具体任务追踪完整的数据流：

**任务**：创建 PowerPoint 演示文稿并添加飞轮动画

##### 步骤 1: 初始化与规划

```
┌─ 用户输入 ─────────────────────────────────────────────────┐
│ "Create a PowerPoint presentation with fly wheel transition" │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ FlowProcessor 状态 ───────────────────────────────────────┐
│ 当前节点: computer-use-001                                 │
│ 节点名称: "启动 PowerPoint"                                 │
│ 节点描述: "打开 PowerPoint 应用程序"                        │
│ 节点 Steps:                                                 │
│   1. 点击开始菜单                                           │
│   2. 搜索 PowerPoint                                        │
│   3. 打开应用                                               │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ GraphGuidedPlanningMiddleware 注入 ──────────────────────┐
│ System Prompt Enhancement:                                  │
│                                                              │
│ ## Workflow Guideline (from Graph)                          │
│                                                              │
│ **Current Milestone**: 启动 PowerPoint                      │
│ **Milestone Goal**: 打开 PowerPoint 应用程序                │
│                                                              │
│ **Available Steps in this Milestone**:                      │
│ 1. 点击开始菜单                                             │
│ 2. 搜索 PowerPoint                                          │
│ 3. 打开应用                                                 │
│                                                              │
│ **Overall Workflow Context**:                               │
│ → Current: 启动 PowerPoint                                  │
│ ○ Upcoming: 创建新演示文稿, 添加飞轮形状, 应用动画, 保存    │
│                                                              │
│ **Important Notes**:                                        │
│ - The guideline provides suggested steps, but you can       │
│   deviate if necessary based on actual screen state         │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ Agent 规划（参考 guideline）──────────────────────────────┐
│ Agent 思考过程:                                              │
│ "Based on the guideline and user task, I need to:           │
│  1. Launch PowerPoint (guideline suggests 3 steps)          │
│  2. Create a new presentation                               │
│  3. Add fly wheel shape                                     │
│  4. Apply Morph transition                                  │
│  Let me create a detailed todo list..."                     │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ TodoListMiddleware 创建任务 ──────────────────────────────┐
│ Agent 调用: write_todos([                                    │
│   "Open PowerPoint application",                            │
│   "Create new blank presentation",                          │
│   "Add title 'AI Automation' to first slide",               │
│   "Insert new slide",                                       │
│   "Insert fly wheel shape on new slide",                    │
│   "Apply Morph transition between slides",                  │
│   "Preview presentation"                                    │
│ ])                                                           │
│                                                              │
│ Todo List 状态:                                              │
│ [ ] 1. Open PowerPoint application                          │
│ [ ] 2. Create new blank presentation                        │
│ [ ] 3. Add title 'AI Automation' to first slide             │
│ [ ] 4. Insert new slide                                     │
│ [ ] 5. Insert fly wheel shape on new slide                  │
│ [ ] 6. Apply Morph transition between slides                │
│ [ ] 7. Preview presentation                                 │
└────────────────────────────────────────────────────────────┘
```

##### 步骤 2: 执行第一个 Todo

```
┌─ 标记 Todo 1 为进行中 ─────────────────────────────────────┐
│ [▶] 1. Open PowerPoint application (in_progress)            │
│ [ ] 2. Create new blank presentation                        │
│ [ ] 3. Add title 'AI Automation' to first slide             │
│ ...                                                          │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ ScreenshotContextMiddleware 注入截图 ─────────────────────┐
│ screenshot_provider() → "D:/screenshots/desktop_143022.png"  │
│                          ↓                                   │
│ 读取文件 → base64 编码                                       │
│                          ↓                                   │
│ 注入到对话:                                                  │
│ HumanMessage(                                                │
│   content=[                                                  │
│     {"type": "text", "text": "[Current Screen State]"},     │
│     {"type": "image_url", "image_url": {                    │
│       "url": "data:image/png;base64,iVBORw0KGgo..."         │
│     }}                                                       │
│   ]                                                          │
│ )                                                            │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ Agent 分析屏幕 ───────────────────────────────────────────┐
│ Agent 观察:                                                  │
│ "Looking at the screenshot, I can see:                       │
│  - Windows desktop with taskbar at bottom                   │
│  - Start button at bottom-left corner (approx. x=30, y=690) │
│  - Several app icons on desktop                             │
│  - Current time shows 14:30                                 │
│                                                              │
│  To open PowerPoint, I should:                              │
│  1. Click the Start button                                  │
│  2. Type 'PowerPoint' in search                             │
│  3. Click the PowerPoint icon from results                  │
│                                                              │
│  Starting with clicking the Start button..."                │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ Agent 选择工具 ───────────────────────────────────────────┐
│ Agent 决策: 使用 click 工具                                  │
│                                                              │
│ Tool Call:                                                   │
│ {                                                            │
│   "name": "click",                                           │
│   "arguments": {                                             │
│     "x": 30,                                                 │
│     "y": 690,                                                │
│     "button": "left"                                         │
│   }                                                          │
│ }                                                            │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ ComputerUseToolsMiddleware 执行 ──────────────────────────┐
│ 接收工具调用 → click(x=30, y=690, button="left")            │
│                          ↓                                   │
│ 委托给 Actor (OAI-Operator)                                  │
│                          ↓                                   │
│ Actor 执行:                                                  │
│ import pyautogui                                             │
│ pyautogui.click(30, 690)                                     │
│                          ↓                                   │
│ 返回结果: "Clicked at (30, 690) with left button"           │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 验证操作结果 ─────────────────────────────────────────────┐
│ Agent: "Let me verify the click worked..."                   │
│                          ↓                                   │
│ 调用 wait(seconds=1.0)  → 等待UI响应                        │
│                          ↓                                   │
│ ScreenshotContextMiddleware → 获取新截图                     │
│                          ↓                                   │
│ Agent 分析新截图:                                            │
│ "Good! The Start menu is now open. I can see the search box │
│  at the top. Now I'll type 'PowerPoint' to search for it."  │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 继续执行 - 输入搜索 ──────────────────────────────────────┐
│ Tool Call: type_text(text="PowerPoint")                      │
│                          ↓                                   │
│ Actor 执行: pyautogui.write("PowerPoint")                    │
│                          ↓                                   │
│ 返回: "Typed: PowerPoint"                                    │
│                          ↓                                   │
│ wait(1.0) → 等待搜索结果                                     │
│                          ↓                                   │
│ 获取新截图 → Agent 分析                                      │
│ "Perfect! I can see PowerPoint app icon in search results   │
│  at position (450, 350). Clicking it now..."                │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 点击 PowerPoint 图标 ─────────────────────────────────────┐
│ Tool Call: click(x=450, y=350, button="left")                │
│                          ↓                                   │
│ Actor 执行 → "Clicked at (450, 350)"                        │
│                          ↓                                   │
│ wait(3.0) → 等待应用启动                                     │
│                          ↓                                   │
│ 获取新截图 → Agent 分析                                      │
│ "Excellent! PowerPoint has opened. I can see the start      │
│  screen with 'New Presentation' options."                   │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 标记 Todo 1 完成 ─────────────────────────────────────────┐
│ [✓] 1. Open PowerPoint application (completed)              │
│ [ ] 2. Create new blank presentation                        │
│ [ ] 3. Add title 'AI Automation' to first slide             │
│ ...                                                          │
└────────────────────────────────────────────────────────────┘
```

##### 步骤 3: 历史管理

```
┌─ 当前对话历史 ─────────────────────────────────────────────┐
│ 消息 1: User - "Create a PowerPoint presentation..."        │
│ 消息 2: System Prompt (增强后，包含 graph guideline)        │
│ 消息 3: Agent - write_todos(...)                             │
│ 消息 4: Tool Result - Todos created                         │
│ 消息 5: Agent - "Starting Todo 1: Open PowerPoint..."       │
│ 消息 6: Screenshot (desktop) - ~15k tokens                  │
│ 消息 7: Agent - "I see the desktop, clicking Start..."      │
│ 消息 8: Tool Call - click(30, 690)                          │
│ 消息 9: Tool Result - "Clicked at (30, 690)"                │
│ 消息 10: wait(1.0)                                           │
│ 消息 11: Screenshot (Start menu open) - ~15k tokens         │
│ 消息 12: Agent - "Start menu opened, typing PowerPoint..."  │
│ 消息 13: Tool Call - type_text("PowerPoint")                │
│ 消息 14: Tool Result - "Typed: PowerPoint"                  │
│ 消息 15: wait(1.0)                                           │
│ 消息 16: Screenshot (search results) - ~15k tokens          │
│ 消息 17: Agent - "I see PowerPoint icon, clicking..."       │
│ 消息 18: Tool Call - click(450, 350)                        │
│ 消息 19: Tool Result - "Clicked at (450, 350)"              │
│ 消息 20: wait(3.0)                                           │
│ 消息 21: Screenshot (PowerPoint opened) - ~15k tokens       │
│ 消息 22: Agent - "PowerPoint opened successfully!"          │
│                                                              │
│ 总计: ~35k tokens                                            │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ FilesystemMiddleware 处理截图 ────────────────────────────┐
│ 检测到大文件（截图）:                                        │
│ - Screenshot 1 (desktop): 500KB → base64: 15k tokens        │
│ - Screenshot 2 (Start menu): 480KB → base64: 14k tokens     │
│ - Screenshot 3 (search): 520KB → base64: 15k tokens         │
│ - Screenshot 4 (PowerPoint): 550KB → base64: 16k tokens     │
│                                                              │
│ 自动 Offload:                                                │
│ - 保存 Screenshot 1 → /tmp/screenshots/ss_001.png           │
│ - 保存 Screenshot 2 → /tmp/screenshots/ss_002.png           │
│ - 保存 Screenshot 3 → /tmp/screenshots/ss_003.png           │
│ - 保存 Screenshot 4 → /tmp/screenshots/ss_004.png           │
│                                                              │
│ 对话中替换为引用:                                            │
│ - 消息 6: "[Screenshot: /tmp/screenshots/ss_001.png]"       │
│ - 消息 11: "[Screenshot: /tmp/screenshots/ss_002.png]"      │
│ - 消息 16: "[Screenshot: /tmp/screenshots/ss_003.png]"      │
│ - 消息 21: "[Screenshot: /tmp/screenshots/ss_004.png]"      │
│                                                              │
│ 优化后对话: ~25k tokens (节省 ~10k tokens)                   │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ SummarizationMiddleware 检查 ─────────────────────────────┐
│ 当前对话大小: 25k tokens                                     │
│ 触发阈值: 50k tokens                                         │
│                                                              │
│ 判断: 未达到阈值，无需总结                                   │
│                                                              │
│ 继续执行下一个 Todo...                                       │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 继续执行 Todo 2-7 ────────────────────────────────────────┐
│ ...执行创建演示文稿、添加标题、插入形状、应用动画等步骤...    │
│                                                              │
│ 每个 Todo 执行过程相同:                                      │
│ 1. 获取截图                                                  │
│ 2. Agent 分析决策                                            │
│ 3. 调用工具执行                                              │
│ 4. 验证结果                                                  │
│ 5. 标记完成                                                  │
│                                                              │
│ 经过 7 个 Todos 后...                                        │
└────────────────────────────────────────────────────────────┘
                          ↓
┌─ 历史累积触发总结 ─────────────────────────────────────────┐
│ 累积对话大小: 52k tokens (超过阈值)                          │
│                                                              │
│ SummarizationMiddleware 触发:                                │
│ 1. 保留最近 10 轮对话（Todo 6-7 的详细执行）                 │
│ 2. 总结 Todo 1-5 的执行:                                     │
│                                                              │
│    """                                                       │
│    ## Completed Tasks Summary (Todos 1-5)                   │
│                                                              │
│    ✓ Todo 1: Opened PowerPoint application                  │
│      - Clicked Start menu                                   │
│      - Searched for PowerPoint                              │
│      - Launched the application successfully                │
│                                                              │
│    ✓ Todo 2: Created new blank presentation                 │
│      - Selected "Blank Presentation" template               │
│      - Presentation editor opened with default slide        │
│                                                              │
│    ✓ Todo 3: Added title to first slide                     │
│      - Clicked title placeholder                            │
│      - Typed "AI Automation"                                │
│      - Title successfully added                             │
│                                                              │
│    ✓ Todo 4: Inserted new slide                             │
│      - Used Insert > New Slide from ribbon                  │
│      - Blank layout selected                                │
│      - New slide added successfully                         │
│                                                              │
│    ✓ Todo 5: Inserted fly wheel shape                       │
│      - Clicked Insert > Shapes > Gear (fly wheel)           │
│      - Drew shape on slide with appropriate size            │
│      - Shape positioned in center                           │
│    """                                                       │
│                                                              │
│ 3. 压缩后对话大小: ~28k tokens (节省 ~24k tokens)            │
│ 4. 继续执行剩余 Todos...                                     │
└────────────────────────────────────────────────────────────┘
```

#### 6. 与现有系统的集成方案

下面提供三种逐步集成的方案，从低风险测试到完全替换：

##### 方案 A: 并行运行模式（测试阶段推荐）

在不影响现有系统的情况下，并行运行 DeepAgent，用于对比测试：

```python
class HybridComputerUseSystem:
    """混合系统：同时支持现有系统和 DeepAgent"""

    def __init__(self, config):
        # 现有系统组件
        self.flow_processor = FlowProcessor(config.graph_path)
        self.teachmode_planner = TeachModePlanner(config)
        self.teachmode_actor = TeachmodeActor(config)
        self.action_history = []

        # 新的 DeepAgent（可选启用）
        self.deep_agent = None
        if config.enable_deepagent:
            self.deep_agent = create_computer_use_agent(
                flow_processor=self.flow_processor,
                actor_model=config.actor_model,
                api_keys=config.api_keys,
                screenshot_provider=self.get_current_screenshot
            )

        # 运行模式
        self.mode = config.mode  # "legacy", "deepagents", "parallel"

    def execute_task(self, user_task: str):
        """根据配置的模式执行任务"""
        if self.mode == "legacy":
            return self._execute_legacy(user_task)
        elif self.mode == "deepagents":
            return self._execute_deepagents(user_task)
        elif self.mode == "parallel":
            return self._execute_parallel(user_task)

    def _execute_legacy(self, user_task):
        """使用现有系统执行（保持原有逻辑）"""
        start_time = time.time()
        actions = []

        while not self.flow_processor.is_complete():
            # Planner 阶段
            plan = self.teachmode_planner.plan(
                graph=self.flow_processor.get_current_node(),
                screenshot=self.get_current_screenshot(),
                history=self.action_history,
                query=user_task
            )

            # Actor 阶段
            action = self.teachmode_actor.act(
                plan=plan,
                screenshot=self.get_current_screenshot()
            )

            # 执行
            self.execute_action(action)
            actions.append(action)
            self.action_history.append(action)

            # 更新状态
            self.flow_processor.update_state(action)

        return {
            "system": "legacy",
            "success": True,
            "actions": actions,
            "duration": time.time() - start_time,
            "tokens": self._estimate_tokens(self.action_history)
        }

    def _execute_deepagents(self, user_task):
        """使用 DeepAgent 执行"""
        start_time = time.time()

        result = self.deep_agent.invoke({
            "messages": [{"role": "user", "content": user_task}]
        })

        return {
            "system": "deepagents",
            "success": True,
            "result": result,
            "duration": time.time() - start_time,
            "tokens": result.get("usage", {}).get("total_tokens", 0)
        }

    def _execute_parallel(self, user_task):
        """并行运行两个系统，对比结果"""
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed

        results = {}

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {
                executor.submit(self._execute_legacy, user_task): "legacy",
                executor.submit(self._execute_deepagents, user_task): "deepagents"
            }

            for future in as_completed(futures):
                system_name = futures[future]
                try:
                    results[system_name] = future.result()
                except Exception as e:
                    results[system_name] = {
                        "system": system_name,
                        "success": False,
                        "error": str(e)
                    }

        # 对比分析
        comparison = self._compare_systems(
            results["legacy"],
            results["deepagents"]
        )

        return {
            "mode": "parallel",
            "legacy_result": results["legacy"],
            "deepagents_result": results["deepagents"],
            "comparison": comparison
        }

    def _compare_systems(self, legacy_result, deep_result):
        """对比两个系统的执行结果"""
        return {
            "success_rate": {
                "legacy": legacy_result.get("success", False),
                "deepagents": deep_result.get("success", False),
                "winner": "tie" if legacy_result.get("success") == deep_result.get("success")
                         else ("deepagents" if deep_result.get("success") else "legacy")
            },
            "execution_time": {
                "legacy": legacy_result.get("duration", 0),
                "deepagents": deep_result.get("duration", 0),
                "speedup": legacy_result.get("duration", 1) / max(deep_result.get("duration", 1), 0.001)
            },
            "token_usage": {
                "legacy": legacy_result.get("tokens", 0),
                "deepagents": deep_result.get("tokens", 0),
                "savings": legacy_result.get("tokens", 0) - deep_result.get("tokens", 0)
            },
            "action_count": {
                "legacy": len(legacy_result.get("actions", [])),
                "deepagents": len(deep_result.get("result", {}).get("messages", []))
            }
        }

# 使用示例
config = Config(
    graph_path="path/to/graph.json",
    enable_deepagent=True,
    mode="parallel",  # 并行运行，对比测试
    actor_model="oai-operator",
    api_keys={"openai": "sk-...", "anthropic": "sk-..."}
)

system = HybridComputerUseSystem(config)
result = system.execute_task("Create a PowerPoint with fly wheel transition")

print(f"Legacy system: {result['comparison']['success_rate']['legacy']}")
print(f"DeepAgent system: {result['comparison']['success_rate']['deepagents']}")
print(f"Speedup: {result['comparison']['execution_time']['speedup']:.2f}x")
print(f"Token savings: {result['comparison']['token_usage']['savings']}")
```

##### 方案 B: 分阶段替换（推荐生产环境）

逐步替换现有组件，降低风险：

**阶段 1：只替换历史管理（1-2周）**

```python
class Phase1_HistoryOnly:
    """阶段1: 只用 DeepAgents 管理历史"""

    def __init__(self, config):
        self.flow_processor = FlowProcessor(config.graph_path)
        self.planner = TeachModePlanner(config)
        self.actor = TeachmodeActor(config)

        # 新增：使用 SummarizationMiddleware
        from deepagents.middleware import SummarizationMiddleware
        self.history_summarizer = SummarizationMiddleware(
            trigger_tokens=50000,
            keep_last_n=10
        )

        # 将 action_history 改为消息格式
        self.history_messages = []

    def execute_step(self, ...):
        # 现有 Planner + Actor 逻辑
        plan = self.planner.plan(...)
        action = self.actor.act(...)

        # 将 action 转换为消息格式
        action_msg = HumanMessage(content=f"Action: {action}")
        self.history_messages.append(action_msg)

        # 检查是否需要总结
        if self._count_tokens(self.history_messages) > 50000:
            # 自动总结
            self.history_messages = self.history_summarizer.summarize(
                self.history_messages
            )
            logger.info("History auto-summarized")

        return action
```

**阶段 2：替换 Planner（2-4周）**

```python
class Phase2_PlannerReplacement:
    """阶段2: 用 DeepAgent 替换 Planner"""

    def __init__(self, config):
        self.flow_processor = FlowProcessor(config.graph_path)
        self.actor = TeachmodeActor(config)  # Actor 暂时保留

        # 创建专门的 Planning Agent
        self.planning_agent = create_deep_agent(
            model="anthropic:claude-sonnet-4-5-20250929",
            system_prompt="""You are a task planning expert for GUI automation.
            Analyze the user's goal, current screen, and workflow guideline.
            Create a detailed todo list for completing the task.""",
            middleware=[
                GraphGuidedPlanningMiddleware(self.flow_processor),
                TodoListMiddleware(),
            ],
            tools=[],  # 只规划，不执行
            backend=StateBackend()
        )

    def execute_task(self, user_task):
        # 使用 DeepAgent 规划
        plan_result = self.planning_agent.invoke({
            "messages": [{"role": "user", "content": user_task}]
        })

        # 提取 todos
        todos = self._extract_todos_from_result(plan_result)

        # 使用现有 Actor 执行每个 todo
        for todo in todos:
            screenshot = self.get_current_screenshot()
            action = self.actor.act(
                task=todo["content"],
                screenshot=screenshot
            )
            self.execute_action(action)

            # 标记 todo 完成
            self._mark_todo_complete(todo["id"])

    def _extract_todos_from_result(self, result):
        """从 agent 结果中提取 todos"""
        # 解析 agent 返回的 todos
        # DeepAgents 会将 todos 存储在 backend 中
        ...
```

**阶段 3：完全替换（4-6周）**

```python
class Phase3_FullReplacement:
    """阶段3: 完全使用 DeepAgent"""

    def __init__(self, config):
        self.flow_processor = FlowProcessor(config.graph_path)

        # 完整的 DeepAgent（包含所有中间件）
        self.agent = create_computer_use_agent(
            flow_processor=self.flow_processor,
            actor_model=config.actor_model,
            api_keys=config.api_keys,
            screenshot_provider=self.get_current_screenshot
        )

    def execute_task(self, user_task):
        """直接委托给 DeepAgent"""
        return self.agent.invoke({
            "messages": [{"role": "user", "content": user_task}]
        })
```

### 代码实现

```python
from deepagents import create_deep_agent
from deepagents.backends import StateBackend, CompositeBackend, StoreBackend
from langchain.agents.middleware import TodoListMiddleware, AgentMiddleware
from langgraph.store.memory import InMemoryStore

# 自定义中间件 1: Graph-Guided Planning Middleware
class GraphGuidedPlanningMiddleware(AgentMiddleware):
    """
    将现有的 Graph guideline 作为上下文注入到规划过程中。
    与 TodoListMiddleware 协同工作，将 graph 中的 milestone 转换为 todos。
    """

    def __init__(self, flow_processor: FlowProcessor):
        self.flow_processor = flow_processor
        self.tools = []  # 不提供工具，只修改系统提示

    def wrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        # 获取当前活跃节点和上下文
        active_node_id, current_node_dict, current_node_state = \
            self.flow_processor.get_active_node_details()

        # 构建 graph context
        graph_context = self._build_graph_context(
            active_node_id, current_node_dict, current_node_state
        )

        # 注入到系统提示
        enhanced_prompt = f"""
{request.system_prompt}

## Workflow Guideline (from Graph)

You have access to a pre-defined workflow guideline that provides structure for this task.

**Current Milestone**: {current_node_dict.get('name', active_node_id)}
**Milestone Goal**: {current_node_dict.get('description', 'No description')}

**Available Steps in this Milestone**:
{graph_context['steps_info']}

**Overall Workflow Context**:
{graph_context['workflow_summary']}

**Important Notes**:
- The guideline provides suggested steps, but you can deviate if necessary
- Use your judgment to adapt steps based on current screen state
- If the guideline doesn't cover your situation, use your best judgment
- Mark tasks complete when milestone conditions are met
"""

        request = request.override(system_prompt=enhanced_prompt)
        return handler(request)

    def _build_graph_context(self, node_id, node_dict, node_state):
        """构建 graph 上下文信息"""
        # 获取当前 milestone 的 steps
        steps = node_dict.get('steps', [])
        steps_info = "\n".join([
            f"{i+1}. {step.get('action', 'No action')}"
            for i, step in enumerate(steps)
        ])

        # 获取整体工作流总结（已完成和待完成的 milestones）
        ordered_nodes = self.flow_processor.graph_manager.get_ordered_nodes()
        workflow_summary = self._summarize_workflow(ordered_nodes, node_id)

        return {
            'steps_info': steps_info,
            'workflow_summary': workflow_summary
        }

    def _summarize_workflow(self, ordered_nodes, current_node_id):
        """总结工作流进度"""
        completed = []
        current = None
        upcoming = []

        found_current = False
        for node in ordered_nodes:
            node_id = node.get('id')
            node_name = node.get('name', node_id)

            if node_id == current_node_id:
                current = node_name
                found_current = True
            elif not found_current:
                # 假设之前的都已完成（这里可以根据实际状态判断）
                completed.append(node_name)
            else:
                upcoming.append(node_name)

        summary = []
        if completed:
            summary.append(f"✓ Completed: {', '.join(completed)}")
        if current:
            summary.append(f"→ Current: {current}")
        if upcoming:
            summary.append(f"○ Upcoming: {', '.join(upcoming)}")

        return "\n".join(summary)


# 自定义中间件 2: Computer Use Tools Middleware
class ComputerUseToolsMiddleware(AgentMiddleware):
    """
    提供 Computer Use 工具（鼠标、键盘、截图等）。
    替代现有的 TeachmodeActor，直接提供工具给 agent。
    """

    def __init__(self, actor_model: str = "oai-operator", api_keys: dict = None):
        self.actor_model = actor_model
        self.api_keys = api_keys

        # 根据 actor_model 初始化对应的 actor
        if actor_model == "oai-operator":
            from useit_ai_run.node_handler.functional_nodes.computer_use.gui.actor.agents import OAIOperatorAgent
            self.actor = OAIOperatorAgent(
                api_key=api_keys.get('openai'),
                logger=None
            )
        # 可以添加其他 actor 类型

        # 定义工具
        self.tools = [
            self._create_click_tool(),
            self._create_type_tool(),
            self._create_scroll_tool(),
            self._create_screenshot_tool(),
            self._create_wait_tool(),
        ]

    def _create_click_tool(self):
        """创建点击工具"""
        from langchain_core.tools import StructuredTool

        def click(x: int, y: int, button: str = "left"):
            """
            Click at the specified screen coordinates.

            Args:
                x: X coordinate on screen
                y: Y coordinate on screen
                button: Mouse button to click ("left", "right", or "middle")

            Returns:
                Status message
            """
            # 这里实际执行点击操作
            # 可以集成现有的 pyautogui 或其他实现
            import pyautogui
            if button == "left":
                pyautogui.click(x, y)
            elif button == "right":
                pyautogui.rightClick(x, y)
            elif button == "middle":
                pyautogui.middleClick(x, y)

            return f"Clicked at ({x}, {y}) with {button} button"

        return StructuredTool.from_function(
            name="click",
            description="Click at specified screen coordinates",
            func=click
        )

    def _create_type_tool(self):
        """创建输入工具"""
        from langchain_core.tools import StructuredTool

        def type_text(text: str):
            """
            Type text at the current cursor position.

            Args:
                text: Text to type

            Returns:
                Status message
            """
            import pyautogui
            pyautogui.write(text)
            return f"Typed: {text}"

        return StructuredTool.from_function(
            name="type_text",
            description="Type text at current cursor position",
            func=type_text
        )

    def _create_scroll_tool(self):
        """创建滚动工具"""
        from langchain_core.tools import StructuredTool

        def scroll(direction: str, amount: int = 3):
            """
            Scroll the screen.

            Args:
                direction: "up" or "down"
                amount: Number of scroll units

            Returns:
                Status message
            """
            import pyautogui
            scroll_amount = amount if direction == "up" else -amount
            pyautogui.scroll(scroll_amount)
            return f"Scrolled {direction} by {amount} units"

        return StructuredTool.from_function(
            name="scroll",
            description="Scroll the screen up or down",
            func=scroll
        )

    def _create_screenshot_tool(self):
        """创建截图工具"""
        from langchain_core.tools import StructuredTool
        import tempfile

        def take_screenshot():
            """
            Take a screenshot of the current screen.

            Returns:
                Path to the screenshot file
            """
            import pyautogui
            screenshot = pyautogui.screenshot()

            # 保存到临时文件
            temp_file = tempfile.NamedTemporaryFile(
                delete=False, suffix='.png'
            )
            screenshot.save(temp_file.name)

            return f"Screenshot saved to {temp_file.name}"

        return StructuredTool.from_function(
            name="screenshot",
            description="Take a screenshot of current screen",
            func=take_screenshot
        )

    def _create_wait_tool(self):
        """创建等待工具"""
        from langchain_core.tools import StructuredTool

        def wait(seconds: float = 1.0):
            """
            Wait for specified duration.

            Args:
                seconds: Duration to wait in seconds

            Returns:
                Status message
            """
            import time
            time.sleep(seconds)
            return f"Waited for {seconds} seconds"

        return StructuredTool.from_function(
            name="wait",
            description="Wait for specified duration",
            func=wait
        )

    def wrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        """添加 Computer Use 相关的系统提示"""
        computer_use_prompt = """
## Computer Use Tools

You have access to tools to control the computer:
- `click(x, y, button)`: Click at screen coordinates
- `type_text(text)`: Type text at cursor position
- `scroll(direction, amount)`: Scroll up or down
- `screenshot()`: Take a screenshot
- `wait(seconds)`: Wait for specified duration

**Important Usage Guidelines**:
1. Always observe the current screen state before taking action
2. Use coordinates carefully - verify positions before clicking
3. Wait after actions that trigger UI changes
4. Take screenshots to verify state changes
5. Break complex operations into smaller steps
"""

        enhanced_prompt = request.system_prompt + "\n\n" + computer_use_prompt
        request = request.override(system_prompt=enhanced_prompt)
        return handler(request)


# 自定义中间件 3: Screenshot Context Middleware
class ScreenshotContextMiddleware(AgentMiddleware):
    """
    自动将屏幕截图注入到对话上下文中。
    类似于 FilesystemMiddleware 的 context offloading，
    但针对图像进行优化。
    """

    def __init__(self, screenshot_provider: Callable[[], str]):
        """
        Args:
            screenshot_provider: 返回最新截图路径的函数
        """
        self.screenshot_provider = screenshot_provider
        self.tools = []

    def wrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        """在每次模型调用前注入最新截图"""
        from langchain_core.messages import HumanMessage

        # 获取最新截图
        screenshot_path = self.screenshot_provider()

        # 编码图像
        import base64
        with open(screenshot_path, "rb") as f:
            screenshot_base64 = base64.b64encode(f.read()).decode()

        # 构建包含图像的消息
        screenshot_message = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": "[Current Screen State - automatically attached]"
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{screenshot_base64}"
                    }
                }
            ]
        )

        # 将截图消息添加到对话中
        messages = list(request.messages)

        # 查找最后一个用户消息，在其后插入截图
        for i in range(len(messages) - 1, -1, -1):
            if messages[i].type == "human":
                messages.insert(i + 1, screenshot_message)
                break
        else:
            # 如果没有用户消息，直接添加
            messages.append(screenshot_message)

        request = request.override(messages=messages)
        return handler(request)


# 创建增强的 Computer Use Agent
def create_computer_use_agent(
    flow_processor: FlowProcessor,
    actor_model: str = "oai-operator",
    api_keys: dict = None,
    screenshot_provider: Callable[[], str] = None,
):
    """
    创建基于 DeepAgents 的 Computer Use Agent（方案 1）

    Args:
        flow_processor: 现有的 FlowProcessor 实例
        actor_model: Actor 模型类型
        api_keys: API 密钥字典
        screenshot_provider: 提供截图路径的函数

    Returns:
        DeepAgent 实例
    """

    # 配置 Backend：混合存储
    backend = CompositeBackend(
        default=StateBackend(),  # 临时文件（如截图、中间结果）
        routes={
            "/guideline/": StoreBackend(store=InMemoryStore()),  # 持久化 guideline
            "/history/": StoreBackend(store=InMemoryStore()),    # 持久化历史
        }
    )

    # 创建 agent
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        system_prompt="""
You are an expert computer use automation agent.

Your goal is to help users automate GUI tasks by:
1. Understanding the user's high-level goal
2. Breaking it down into executable steps
3. Executing each step using computer control tools
4. Verifying success and adapting as needed

You have access to:
- A workflow guideline (graph) that provides suggested steps
- Computer control tools (click, type, scroll, etc.)
- Task planning tools (todos)
- File system for storing artifacts

Follow the guideline when helpful, but adapt based on actual screen state.
Always verify your actions and handle errors gracefully.
""",
        middleware=[
            # 1. Graph-Guided Planning - 注入 guideline context
            GraphGuidedPlanningMiddleware(flow_processor),

            # 2. Todo List - 任务规划（DeepAgents 内置）
            TodoListMiddleware(),

            # 3. Computer Use Tools - 执行工具
            ComputerUseToolsMiddleware(actor_model=actor_model, api_keys=api_keys),

            # 4. Screenshot Context - 自动注入屏幕截图
            ScreenshotContextMiddleware(screenshot_provider=screenshot_provider),

            # 5. FilesystemMiddleware - 文件操作（DeepAgents 内置）
            # 用于存储截图、日志等

            # 6. SummarizationMiddleware - 历史管理（DeepAgents 内置）
            # 自动总结长对话
        ],
        backend=backend,
        checkpointer=MemorySaver(),  # 状态持久化
    )

    return agent


# 使用示例
from useit_ai_run.workflow_management import FlowProcessor

# 初始化 FlowProcessor（使用现有代码）
flow_processor = FlowProcessor(graph_path="path/to/graph.json")

# 创建 agent
agent = create_computer_use_agent(
    flow_processor=flow_processor,
    actor_model="oai-operator",
    api_keys={"openai": "sk-..."},
    screenshot_provider=lambda: "path/to/current_screenshot.png"
)

# 执行任务
result = agent.invoke({
    "messages": [
        {
            "role": "user",
            "content": "Create a PowerPoint presentation with a fly wheel transition"
        }
    ]
})
```

### 优势

1. **保留现有投资**
   - Graph guideline 机制保留
   - 可以继续使用现有的 trace 数据
   - FlowProcessor 状态管理保留

2. **增强规划能力**
   - TodoListMiddleware 提供动态任务分解
   - Graph 作为参考而非硬约束
   - Agent 可以根据实际情况调整

3. **自动历史管理**
   - SummarizationMiddleware 自动总结
   - 不再需要手动管理 action_history
   - 避免上下文溢出

4. **更好的工具抽象**
   - Computer Use 工具标准化
   - 易于添加新工具
   - 工具调用有日志和监控

### 劣势

1. **架构复杂度增加**
   - 需要维护两套系统（Graph + DeepAgents）
   - 中间件开发有学习曲线

2. **迁移成本中等**
   - 需要重构现有的 Planner/Actor
   - 需要适配接口

---

## 方案 2：完全基于 DeepAgents - 移除 Graph，纯 Agent 驱动

### 核心思路

完全移除预定义的 Graph guideline，让 Agent 自主规划和执行。使用 DeepAgents 的 TodoList 和 SubAgent 机制实现任务分解和隔离。

### 架构设计

```python
from deepagents import create_deep_agent, SubAgent
from deepagents.backends import CompositeBackend, StateBackend, StoreBackend
from langgraph.store.memory import InMemoryStore
from langchain.agents.middleware import AgentMiddleware

# 自定义中间件：RAG Knowledge Middleware
class RAGKnowledgeMiddleware(AgentMiddleware):
    """
    提供 RAG 知识库支持，替代 Graph guideline。
    从历史 traces 中学习任务模式。
    """

    def __init__(self, trace_db_path: str):
        """
        Args:
            trace_db_path: Trace 数据库路径（可以是向量数据库）
        """
        self.trace_db_path = trace_db_path
        # 初始化向量数据库
        from langchain_community.vectorstores import Chroma
        from langchain_openai import OpenAIEmbeddings

        self.vectorstore = Chroma(
            persist_directory=trace_db_path,
            embedding_function=OpenAIEmbeddings()
        )
        self.tools = []

    def wrap_model_call(self, request: ModelRequest, handler) -> ModelResponse:
        """根据任务检索相关的历史 traces"""
        # 从用户消息中提取任务描述
        task_description = self._extract_task_description(request.messages)

        # 检索相关的 traces
        similar_traces = self.vectorstore.similarity_search(
            task_description, k=3
        )

        # 构建 RAG context
        rag_context = self._build_rag_context(similar_traces)

        # 注入到系统提示
        enhanced_prompt = f"""
{request.system_prompt}

## Knowledge from Similar Tasks

Based on similar tasks performed before, here are some relevant patterns:

{rag_context}

**Note**: These are examples from past successful executions. Use them as reference,
but adapt based on the current screen state and your judgment.
"""

        request = request.override(system_prompt=enhanced_prompt)
        return handler(request)

    def _extract_task_description(self, messages):
        """从消息中提取任务描述"""
        for msg in reversed(messages):
            if msg.type == "human":
                return msg.content
        return ""

    def _build_rag_context(self, similar_traces):
        """从检索到的 traces 构建上下文"""
        context_parts = []

        for i, trace in enumerate(similar_traces, 1):
            trace_data = trace.page_content
            context_parts.append(f"""
### Example {i}
{trace_data}
""")

        return "\n".join(context_parts)


# 创建纯 Agent 驱动的 Computer Use Agent
def create_autonomous_computer_use_agent(
    api_keys: dict,
    trace_db_path: str,
    actor_model: str = "oai-operator",
):
    """
    创建完全自主的 Computer Use Agent（方案 2）

    无需预定义 Graph，完全依靠 Agent 的规划能力。

    Args:
        api_keys: API 密钥
        trace_db_path: 历史 trace 数据库路径
        actor_model: Actor 模型

    Returns:
        DeepAgent 实例
    """

    # 定义专门的子 Agent

    # 1. Vision Analysis SubAgent - 专门分析屏幕状态
    vision_analysis_subagent = SubAgent(
        name="vision-analyzer",
        description="Specialized agent for analyzing screenshots and GUI state. "
                    "Use this to understand what's currently on screen, identify UI elements, "
                    "and determine available actions.",
        system_prompt="""
You are an expert at analyzing GUI screenshots and identifying UI elements.

Your task is to:
1. Describe what's currently visible on screen
2. Identify all interactive elements (buttons, inputs, menus, etc.)
3. Note their positions and states
4. Suggest what actions are possible

Be precise about coordinates and element descriptions.
""",
        tools=[],  # 只需视觉分析，不需要工具
        model="anthropic:claude-sonnet-4-5-20250929",
    )

    # 2. Action Planning SubAgent - 专门规划动作序列
    action_planning_subagent = SubAgent(
        name="action-planner",
        description="Specialized agent for planning sequences of computer actions. "
                    "Use this to break down high-level goals into detailed action steps.",
        system_prompt="""
You are an expert at planning computer automation sequences.

Given a high-level goal and current screen state, create a detailed action plan:
1. Break down the goal into specific, executable steps
2. For each step, specify exact actions (click, type, wait, etc.)
3. Include verification steps
4. Handle potential errors

Be specific about coordinates, timing, and expected outcomes.
""",
        tools=[],  # 只规划，不执行
        model="anthropic:claude-sonnet-4-5-20250929",
    )

    # 配置 Backend
    backend = CompositeBackend(
        default=StateBackend(),
        routes={
            "/knowledge/": StoreBackend(store=InMemoryStore()),
            "/screenshots/": StateBackend(),  # 截图临时存储
            "/logs/": StoreBackend(store=InMemoryStore()),  # 日志持久化
        }
    )

    # 创建主 Agent
    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        system_prompt="""
You are an autonomous computer use automation agent.

Your mission is to help users automate any GUI task by:
1. Understanding their high-level goal
2. Analyzing the current screen state
3. Planning a sequence of actions
4. Executing each action carefully
5. Verifying success and adapting as needed

**Your Capabilities**:
- You can see the screen through screenshots
- You can control mouse and keyboard
- You can delegate analysis to specialized sub-agents
- You can learn from past successful automations (via RAG)
- You can plan complex multi-step workflows

**Your Approach**:
1. Start by understanding the goal and current state
2. Use the vision-analyzer sub-agent to understand the screen
3. Use the action-planner sub-agent to create a detailed plan
4. Convert the plan into todos for tracking
5. Execute each step, verify, and adapt as needed

**Important Principles**:
- Always verify the current state before acting
- Take screenshots to confirm changes
- Wait appropriately after actions
- Handle errors gracefully
- Ask for clarification when uncertain
""",
        tools=[],  # Computer Use 工具会由中间件添加
        middleware=[
            # 1. Todo List - 任务规划
            TodoListMiddleware(),

            # 2. RAG Knowledge - 从历史学习
            RAGKnowledgeMiddleware(trace_db_path=trace_db_path),

            # 3. Computer Use Tools
            ComputerUseToolsMiddleware(
                actor_model=actor_model,
                api_keys=api_keys
            ),

            # 4. Screenshot Context
            ScreenshotContextMiddleware(
                screenshot_provider=lambda: get_current_screenshot()
            ),

            # 5. SubAgent - 委派给专门的 agent
            # (已通过 subagents 参数配置)
        ],
        subagents=[
            vision_analysis_subagent,
            action_planning_subagent,
        ],
        backend=backend,
        checkpointer=MemorySaver(),
        store=InMemoryStore(),
    )

    return agent


# 使用示例
agent = create_autonomous_computer_use_agent(
    api_keys={"openai": "sk-...", "anthropic": "sk-..."},
    trace_db_path="./trace_knowledge_db",
    actor_model="oai-operator"
)

# 执行任务 - 无需 graph
result = agent.invoke({
    "messages": [
        {
            "role": "user",
            "content": """
Create a PowerPoint presentation with the following:
1. Title slide with "AI Automation"
2. Add a fly wheel shape on slide 2
3. Apply Morph transition between slides
4. Preview the presentation
"""
        }
    ]
})

# Agent 会：
# 1. 使用 write_todos 创建任务列表
# 2. 使用 vision-analyzer 分析屏幕
# 3. 使用 action-planner 规划详细步骤
# 4. 执行每个步骤并验证
# 5. 自动总结历史以避免上下文溢出
```

### 优势

1. **完全自主**
   - 无需预定义 graph
   - Agent 可以处理任何 GUI 任务
   - 更强的泛化能力

2. **简化架构**
   - 移除 FlowProcessor
   - 移除 graph 管理代码
   - 更清晰的代码结构

3. **更好的适应性**
   - 可以处理 graph 未覆盖的情况
   - 动态调整计划
   - 从错误中学习

4. **强大的子 Agent**
   - Vision Analyzer 专注屏幕分析
   - Action Planner 专注规划
   - 各司其职，隔离上下文

### 劣势

1. **失去显式控制**
   - 没有明确的 graph 约束
   - 难以预测 agent 行为
   - 可能偏离预期路径

2. **需要更多训练数据**
   - RAG 需要大量高质量 traces
   - 初期可能性能不佳

3. **调试困难**
   - Agent 决策过程不透明
   - 错误原因难以定位

---

## 方案 3：混合模式 - Graph 作为验证器和安全网

### 核心思路

让 Agent 自主规划和执行，但使用 Graph 作为验证器：
- Agent 首先尝试自主执行
- 如果 Agent 偏离太多或出错，Graph 提供纠正建议
- Graph 作为"安全网"而非"铁轨"

### 架构设计

```python
# 自定义中间件：Graph Validator Middleware
class GraphValidatorMiddleware(AgentMiddleware):
    """
    使用 Graph 验证 Agent 的计划和行动。
    不强制 Agent 遵循 Graph，但在偏离时提供警告和建议。
    """

    def __init__(self, flow_processor: FlowProcessor, enable_correction: bool = True):
        self.flow_processor = flow_processor
        self.enable_correction = enable_correction
        self.tools = [
            self._create_validate_plan_tool(),
            self._create_get_guideline_suggestion_tool(),
        ]

    def _create_validate_plan_tool(self):
        """创建计划验证工具"""
        from langchain_core.tools import StructuredTool

        def validate_plan(planned_actions: list[str]):
            """
            Validate your planned actions against the guideline graph.

            Args:
                planned_actions: List of actions you plan to take

            Returns:
                Validation result with suggestions
            """
            # 获取当前节点的预期步骤
            active_node_id, current_node_dict, _ = \
                self.flow_processor.get_active_node_details()

            expected_steps = current_node_dict.get('steps', [])

            # 简单的相似度检查
            validation = self._compare_with_guideline(
                planned_actions, expected_steps
            )

            return validation

        return StructuredTool.from_function(
            name="validate_plan",
            description="Validate your plan against the workflow guideline",
            func=validate_plan
        )

    def _create_get_guideline_suggestion_tool(self):
        """创建获取建议工具"""
        from langchain_core.tools import StructuredTool

        def get_guideline_suggestion():
            """
            Get suggested next steps from the workflow guideline.

            Returns:
                Suggested steps from guideline
            """
            active_node_id, current_node_dict, current_node_state = \
                self.flow_processor.get_active_node_details()

            steps = current_node_dict.get('steps', [])
            current_step_idx = current_node_state.get('current_step_index', 0)

            if current_step_idx < len(steps):
                suggested_step = steps[current_step_idx]
                return f"""
Suggested next step from guideline:
{suggested_step.get('action', 'No suggestion')}

Note: This is a suggestion based on the guideline.
You can follow it or adapt based on current screen state.
"""
            else:
                return "No more steps in guideline for current milestone."

        return StructuredTool.from_function(
            name="get_guideline_suggestion",
            description="Get suggested next steps from guideline",
            func=get_guideline_suggestion
        )

    def _compare_with_guideline(self, planned_actions, expected_steps):
        """比较计划与 guideline"""
        # 这里可以使用 LLM 进行语义比较
        # 简化版本：检查关键词匹配

        expected_actions = [
            step.get('action', '') for step in expected_steps
        ]

        # 计算相似度
        from difflib import SequenceMatcher
        similarity = SequenceMatcher(
            None,
            str(planned_actions),
            str(expected_actions)
        ).ratio()

        if similarity > 0.7:
            return {
                "status": "aligned",
                "message": "Your plan aligns well with the guideline.",
                "similarity": similarity
            }
        elif similarity > 0.4:
            return {
                "status": "partial",
                "message": "Your plan partially matches the guideline. "
                          "Consider reviewing the suggested steps.",
                "similarity": similarity,
                "suggestions": expected_actions
            }
        else:
            return {
                "status": "divergent",
                "message": "Your plan significantly differs from the guideline. "
                          "This might be fine if the screen state requires it, "
                          "but please verify your approach.",
                "similarity": similarity,
                "guideline_steps": expected_actions
            }


# 创建混合模式 Agent
def create_hybrid_computer_use_agent(
    flow_processor: FlowProcessor,
    api_keys: dict,
    trace_db_path: str,
    actor_model: str = "oai-operator",
):
    """
    创建混合模式 Computer Use Agent（方案 3）

    Agent 自主规划，Graph 作为验证器和安全网。

    Args:
        flow_processor: FlowProcessor 实例
        api_keys: API 密钥
        trace_db_path: Trace 数据库路径
        actor_model: Actor 模型

    Returns:
        DeepAgent 实例
    """

    backend = CompositeBackend(
        default=StateBackend(),
        routes={
            "/knowledge/": StoreBackend(store=InMemoryStore()),
            "/guideline/": StoreBackend(store=InMemoryStore()),
        }
    )

    agent = create_deep_agent(
        model="anthropic:claude-sonnet-4-5-20250929",
        system_prompt="""
You are an autonomous computer use automation agent with guideline assistance.

**Your Mission**:
Help users automate GUI tasks by planning and executing actions autonomously.

**Your Resources**:
1. Computer control tools (click, type, scroll, etc.)
2. A workflow guideline that provides suggested steps
3. Tools to validate your plans against the guideline
4. Knowledge from past successful automations

**Your Approach**:
1. Understand the user's goal
2. Analyze the current screen state
3. Create your own plan using your best judgment
4. OPTIONAL: Validate your plan against the guideline using `validate_plan`
5. OPTIONAL: Get suggestions from guideline using `get_guideline_suggestion`
6. Execute your plan step by step
7. Verify and adapt as needed

**Important Principles**:
- You are AUTONOMOUS - you make the decisions
- The guideline is a REFERENCE, not a requirement
- Use your judgment based on actual screen state
- Validate with guideline when uncertain
- Adapt if the guideline doesn't fit the situation

**When to use guideline tools**:
- When you're uncertain about the next step
- When you want to verify your plan
- When you encounter an unexpected state
- When you want to see if there's a known solution

**When to ignore guideline**:
- When the screen state differs from guideline expectations
- When you have a better approach
- When the guideline step doesn't make sense
""",
        middleware=[
            # 1. Todo List
            TodoListMiddleware(),

            # 2. Graph Validator - 提供验证工具
            GraphValidatorMiddleware(flow_processor, enable_correction=True),

            # 3. RAG Knowledge
            RAGKnowledgeMiddleware(trace_db_path=trace_db_path),

            # 4. Computer Use Tools
            ComputerUseToolsMiddleware(
                actor_model=actor_model,
                api_keys=api_keys
            ),

            # 5. Screenshot Context
            ScreenshotContextMiddleware(
                screenshot_provider=lambda: get_current_screenshot()
            ),
        ],
        subagents=[
            # Vision Analyzer
            SubAgent(
                name="vision-analyzer",
                description="Analyze screenshots and GUI state",
                system_prompt="You are an expert at analyzing GUI screenshots...",
                tools=[],
            ),
        ],
        backend=backend,
        checkpointer=MemorySaver(),
    )

    return agent


# 使用示例
agent = create_hybrid_computer_use_agent(
    flow_processor=flow_processor,
    api_keys={"openai": "sk-...", "anthropic": "sk-..."},
    trace_db_path="./trace_knowledge_db",
    actor_model="oai-operator"
)

# Agent 工作流程：
# 1. 用户："Create a PPT with fly wheel transition"
# 2. Agent 使用 write_todos 创建计划
# 3. Agent 可选使用 validate_plan 验证计划
# 4. Agent 执行每个步骤
# 5. 如果遇到问题，使用 get_guideline_suggestion 获取建议
# 6. 继续执行直到完成
```

### 优势

1. **平衡自主性和可控性**
   - Agent 有自主决策权
   - Graph 提供安全网
   - 最佳的两个世界

2. **渐进式信任**
   - 可以先依赖 guideline
   - 逐步增加 agent 自主性
   - 降低风险

3. **更好的可调试性**
   - 可以看到 agent 何时偏离 guideline
   - 可以分析为什么偏离
   - 便于优化

4. **保留现有投资**
   - Graph 数据继续有用
   - 可以逐步减少对 graph 的依赖

### 劣势

1. **架构仍然复杂**
   - 需要维护 Graph 和 Agent 两套
   - 验证逻辑需要额外开发

2. **潜在冲突**
   - Agent 和 Graph 的建议可能冲突
   - 需要明确优先级

---

## 方案对比总结

| 维度 | 方案 1：渐进式迁移 | 方案 2：纯 Agent | 方案 3：混合模式 |
|------|------------------|----------------|----------------|
| **Graph 依赖** | 高（保留为主要引导） | 无（完全移除） | 中（作为验证器） |
| **自主性** | 低-中 | 高 | 中-高 |
| **可控性** | 高 | 低 | 中 |
| **迁移成本** | 中 | 高 | 中 |
| **架构复杂度** | 高 | 低 | 中 |
| **泛化能力** | 低 | 高 | 中-高 |
| **调试难度** | 低 | 高 | 中 |
| **风险** | 低 | 高 | 中 |
| **适合场景** | 保守迁移，稳定优先 | 完全重构，创新优先 | 平衡方案 |

---

## 推荐方案

### 短期（1-2 月）：方案 1 - 渐进式迁移

**理由**：
1. 风险最低，可以逐步验证
2. 保留现有投资，不浪费 graph 数据
3. 立即获得 DeepAgents 的优势（历史管理、工具抽象）
4. 为后续演进打基础

**实施步骤**：
1. Week 1-2: 实现核心中间件（GraphGuidedPlanning, ComputerUseTools）
2. Week 3-4: 集成到现有系统，并行测试
3. Week 5-6: 逐步替换现有 Planner/Actor
4. Week 7-8: 优化和稳定化

### 中期（3-6 月）：方案 3 - 混合模式

**理由**：
1. 在方案 1 基础上增加自主性
2. Graph 变成可选的参考
3. 积累 Agent 自主决策的经验
4. 降低对 graph 的依赖

**实施步骤**：
1. 实现 GraphValidatorMiddleware
2. 将 GraphGuidedPlanning 改为可选
3. 增加 RAG 知识库
4. 逐步减少对 graph 的依赖

### 长期（6+ 月）：方案 2 - 纯 Agent

**理由**：
1. 完全自主，最大泛化能力
2. 架构最简洁
3. RAG 知识库已积累足够数据
4. Agent 决策能力已得到验证

**实施步骤**：
1. 移除 FlowProcessor 和 Graph 依赖
2. 完全依靠 RAG + Agent 规划
3. 优化子 Agent 系统
4. 持续学习和改进

---

## 技术细节和注意事项

### 1. Screenshot 管理

DeepAgents 的 FilesystemMiddleware 会自动处理大文件，但截图需要特殊处理：

```python
# 优化截图大小以节省 tokens
def optimize_screenshot(screenshot_path: str, max_size: int = 1024):
    """将截图压缩到合适大小"""
    from PIL import Image

    img = Image.open(screenshot_path)

    # 调整大小
    img.thumbnail((max_size, max_size))

    # 保存
    optimized_path = screenshot_path.replace('.png', '_optimized.png')
    img.save(optimized_path, optimize=True, quality=85)

    return optimized_path
```

### 2. Token 使用优化

```python
# 使用 DeepAgents 的自动优化
agent = create_deep_agent(
    # ... 其他配置 ...

    # Anthropic prompt caching - 缓存系统提示
    # SummarizationMiddleware - 自动总结历史
    # 这两个已经在 create_deep_agent 中自动配置
)

# 额外优化：截图缓存
class ScreenshotCacheMiddleware(AgentMiddleware):
    """缓存截图，避免重复传输相同画面"""

    def __init__(self):
        self.last_screenshot_hash = None
        self.last_screenshot_message = None

    def wrap_model_call(self, request, handler):
        # 计算截图哈希
        screenshot_hash = self._hash_screenshot(get_current_screenshot())

        if screenshot_hash == self.last_screenshot_hash:
            # 使用缓存的消息
            # 添加文本说明而非图像
            cached_message = HumanMessage(
                content="[Screen unchanged from last observation]"
            )
        else:
            # 新截图
            self.last_screenshot_hash = screenshot_hash
            # ... 添加截图 ...

        return handler(request)
```

### 3. 错误处理和重试

```python
# DeepAgents 本身不提供重试，需要手动实现
from tenacity import retry, stop_after_attempt, wait_exponential

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10)
)
def execute_with_retry(agent, task):
    """执行任务，失败时重试"""
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": task}]})

        # 检查是否成功
        if result.get("error"):
            raise Exception(result["error"])

        return result
    except Exception as e:
        logger.error(f"Task execution failed: {e}")
        raise
```

### 4. 多模态支持

```python
# DeepAgents 原生支持多模态
# 可以在消息中直接包含图像

messages = [
    {
        "role": "user",
        "content": [
            {
                "type": "text",
                "text": "What do you see in this screenshot?"
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{screenshot_base64}"
                }
            }
        ]
    }
]
```

---

## 迁移路线图

### Phase 1: 准备阶段（2 周）

- [ ] 学习 DeepAgents 核心概念
- [ ] 设计中间件架构
- [ ] 准备测试数据（选择代表性的 trace）
- [ ] 搭建开发环境

### Phase 2: MVP 开发（4 周）

- [ ] 实现 GraphGuidedPlanningMiddleware
- [ ] 实现 ComputerUseToolsMiddleware
- [ ] 集成到现有系统（并行运行）
- [ ] 测试核心功能

### Phase 3: 验证和优化（2 周）

- [ ] 对比新旧系统性能
- [ ] 优化 token 使用
- [ ] 优化响应速度
- [ ] 修复 bug

### Phase 4: 全面迁移（2 周）

- [ ] 逐步替换现有组件
- [ ] 更新文档
- [ ] 培训团队
- [ ] 监控生产环境

---

## 结论

基于你的现有系统和需求，我推荐采用**渐进式迁移策略**：

1. **立即开始**：方案 1（渐进式迁移）
   - 保留 Graph guideline
   - 使用 DeepAgents 增强规划、执行和历史管理
   - 低风险，高收益

2. **中期演进**：方案 3（混合模式）
   - Graph 从"铁轨"变成"安全网"
   - 增加 Agent 自主性
   - 积累经验和数据

3. **长期目标**：方案 2（纯 Agent）
   - 完全自主的 Agent
   - 最大灵活性和泛化能力
   - 最简洁的架构

这个路线图可以让你：
- ✅ 保护现有投资
- ✅ 逐步验证新技术
- ✅ 降低迁移风险
- ✅ 持续改进和学习
- ✅ 最终获得最先进的 Agent 系统
