# Excel Node Handler V2 - 带 Skills 的完整流程

## 概述

ExcelNodeHandlerV2 是一个**纯桥接层**，负责协调以下组件：
- **FlowProcessor** - 工作流引擎
- **ExcelAgent** - Excel 决策 Agent（Planner）
- **Backend Executor** - 后端代码执行器（PowerShell/Python）
- **Skills System** - 技能系统（提供领域知识）

**核心特点**：
- 异步生成器架构（`AsyncGenerator[Dict, None]`）
- 暂停/恢复机制（等待后端执行）
- 流式推理输出（实时显示思考过程）
- Skills 自动集成（通过 NodeContext）

---

## 完整流程图

```mermaid
graph TD
    Start([FlowProcessor.step 调用 Handler]) --> CheckExecResult{有 execution_result?}

    %% ========== 首次调用分支 ==========
    CheckExecResult -->|否：首次调用| ParseConfig[解析节点配置<br/>user_goal, node_instruction]
    ParseConfig --> ExtractSnapshot[尝试提取 Snapshot<br/>从 node_state]
    ExtractSnapshot --> HasSnapshot{有 Snapshot?}

    HasSnapshot -->|否| EmitGetSnapshot[发送获取 Snapshot 的<br/>PowerShell 代码]
    EmitGetSnapshot --> EmitToolCall1[Yield tool_call 事件]
    EmitToolCall1 --> WaitSnapshot[Yield NodeCompleteEvent<br/>waiting_for_execution=true]
    WaitSnapshot --> End1([返回，等待后端执行])

    HasSnapshot -->|是| LoadSkills[加载 Skills<br/>从 NodeContext]
    LoadSkills --> GetSkillsPrompt[调用 ctx.get_skills_prompt]
    GetSkillsPrompt --> CreateAgent[创建 ExcelAgent<br/>传入 planner_model, api_keys]
    CreateAgent --> PrepareContext[准备 AgentContext<br/>包含 skills_prompt]
    PrepareContext --> RunAgent[调用 agent.run<br/>启动决策循环 max_steps=10]

    RunAgent --> AgentLoop{Agent 事件循环}

    %% ========== Agent 事件处理 ==========
    AgentLoop -->|step_start| YieldCuaStart[Yield cua_start<br/>步骤开始]
    YieldCuaStart --> AgentLoop

    AgentLoop -->|reasoning_delta| YieldDelta[Yield cua_delta<br/>流式推理内容]
    YieldDelta --> AgentLoop

    AgentLoop -->|plan_complete| YieldPlanComplete[Yield planner_complete<br/>规划完成]
    YieldPlanComplete --> RecordAction[记录 action 到<br/>RuntimeStateManager]
    RecordAction --> AgentLoop

    AgentLoop -->|tool_call| YieldToolCall[Yield tool_call 事件<br/>发送执行代码请求]
    YieldToolCall --> YieldCuaEnd1[Yield cua_end<br/>当前步骤完成]
    YieldCuaEnd1 --> AgentLoop

    AgentLoop -->|wait_for_execution| SaveState[保存状态到 handler_result<br/>step, cua_id, planner_content]
    SaveState --> YieldNodeIncomplete[Yield NodeCompleteEvent<br/>is_completed=false<br/>waiting_for_execution=true]
    YieldNodeIncomplete --> End2([返回，等待后端执行])

    AgentLoop -->|task_completed| CompleteAction[标记 action 完成<br/>RuntimeStateManager]
    CompleteAction --> YieldNodeComplete[Yield NodeCompleteEvent<br/>is_completed=true]
    YieldNodeComplete --> End3([返回，节点完成])

    AgentLoop -->|max_steps_reached| YieldMaxSteps[Yield NodeCompleteEvent<br/>达到最大步数<br/>is_completed=true]
    YieldMaxSteps --> End4([返回，节点完成])

    AgentLoop -->|error| YieldError[Yield ErrorEvent<br/>错误信息]
    YieldError --> End5([返回，节点失败])

    %% ========== 执行回调分支 ==========
    CheckExecResult -->|是：执行回调| ParseExecResult[解析 execution_result<br/>success, error, snapshot]
    ParseExecResult --> ExtractNewSnapshot[提取新的 Snapshot<br/>从 execution_result]
    ExtractNewSnapshot --> LoadPrevState[加载之前的状态<br/>step_count, step_history]
    LoadPrevState --> UpdateHistory[更新 step_history<br/>标记上一步执行状态]
    UpdateHistory --> CompleteOldAction[完成上一个 action<br/>RuntimeStateManager]
    CompleteOldAction --> LoadSkills2[加载 Skills<br/>从 NodeContext]
    LoadSkills2 --> GetSkillsPrompt2[调用 ctx.get_skills_prompt]
    GetSkillsPrompt2 --> CreateAgent2[创建 ExcelAgent]
    CreateAgent2 --> PrepareContext2[准备 AgentContext<br/>包含 skills_prompt]
    PrepareContext2 --> RunSingleStep[调用 agent.step_streaming<br/>单步决策]

    RunSingleStep --> SingleStepLoop{单步事件循环}

    SingleStepLoop -->|reasoning_delta| YieldDelta2[Yield cua_delta]
    YieldDelta2 --> SingleStepLoop

    SingleStepLoop -->|plan_complete| YieldPlanComplete2[Yield planner_complete]
    YieldPlanComplete2 --> RecordAction2[记录 action 到<br/>RuntimeStateManager]
    RecordAction2 --> SingleStepLoop

    SingleStepLoop -->|step_complete| CheckComplete{检查 step.is_completed}

    CheckComplete -->|是：任务完成| CompleteAction2[标记 action 完成]
    CompleteAction2 --> YieldNodeComplete2[Yield NodeCompleteEvent<br/>is_completed=true]
    YieldNodeComplete2 --> End6([返回，节点完成])

    CheckComplete -->|否：需要继续| CheckHasCode{检查 step.action.code}
    CheckHasCode -->|有代码| YieldToolCall2[Yield tool_call<br/>发送新的执行请求]
    YieldToolCall2 --> YieldNodeIncomplete2[Yield NodeCompleteEvent<br/>waiting_for_execution=true]
    YieldNodeIncomplete2 --> End7([返回，等待后端执行])

    CheckHasCode -->|无代码| YieldError2[Yield ErrorEvent<br/>"No action generated"]
    YieldError2 --> End8([返回，节点失败])

    SingleStepLoop -->|error| YieldError3[Yield ErrorEvent]
    YieldError3 --> End9([返回，节点失败])

    %% ========== 样式定义 ==========
    classDef processStyle fill:#e1f5ff,stroke:#01579b,stroke-width:2px
    classDef decisionStyle fill:#fff9c4,stroke:#f57f17,stroke-width:2px
    classDef actionStyle fill:#c8e6c9,stroke:#388e3c,stroke-width:2px
    classDef eventStyle fill:#f8bbd0,stroke:#c2185b,stroke-width:2px
    classDef endStyle fill:#ffccbc,stroke:#bf360c,stroke-width:2px
    classDef skillStyle fill:#e1bee7,stroke:#7b1fa2,stroke-width:3px

    class ParseConfig,ExtractSnapshot,ParseExecResult,ExtractNewSnapshot,LoadPrevState,UpdateHistory processStyle
    class CheckExecResult,HasSnapshot,CheckComplete,CheckHasCode decisionStyle
    class EmitGetSnapshot,CreateAgent,RunAgent,CreateAgent2,RunSingleStep,RecordAction,RecordAction2,CompleteAction,CompleteAction2,CompleteOldAction actionStyle
    class YieldCuaStart,YieldDelta,YieldPlanComplete,YieldToolCall,YieldCuaEnd1,YieldNodeIncomplete,YieldNodeComplete,YieldMaxSteps,YieldError eventStyle
    class End1,End2,End3,End4,End5,End6,End7,End8,End9 endStyle
    class LoadSkills,GetSkillsPrompt,LoadSkills2,GetSkillsPrompt2,PrepareContext,PrepareContext2 skillStyle
```

---

## 关键概念详解

### 1. **暂停/恢复机制**

Handler 通过 `NodeCompleteEvent` 的 `is_node_completed` 和 `handler_result` 字段实现暂停/恢复：

```python
# 暂停（等待执行）
yield NodeCompleteEvent(
    node_id=ctx.node_id,
    is_node_completed=False,  # ← 节点未完成
    handler_result={
        "waiting_for_execution": True,  # ← 等待后端执行
        "step": step_count,
        "cua_id": cua_id,
        "planner_content": planner_content,  # ← 保存 Planner 输出
        "step_history": step_history,  # ← 保存历史
    }
)
```

**FlowProcessor 行为**：
- 看到 `is_node_completed=False` → 不推进到下一个节点
- 将 `handler_result` 保存到 `node_state`
- Backend 执行代码后，通过 `execution_result` 回调

**恢复时**：
```python
# Handler 从 node_state 恢复状态
prev_state = ctx.node_state.get("handler_result", {})
step_count = prev_state.get("step", 1)
planner_content = prev_state.get("planner_content", {})
step_history = prev_state.get("step_history", [])
```

---

### 2. **Skills 集成流程**

#### **阶段 1：FlowProcessor 加载 Skills**

```python
# flow_processor.py step() 方法
node_data = node_dict.get("data", {})
skill_names = node_data.get("skills", [])       # ["excel-charting"]
skill_folder = node_data.get("skill_folder")    # 自定义目录

if skill_names:
    cache = SkillCache()
    for skill_name in skill_names:
        skill = cache.get_skill(
            skill_name,
            project_root=os.getcwd(),
            skill_folder=skill_folder,  # ← 优先从自定义目录加载
        )
        loaded_skills[skill_name] = skill

# 传递给 NodeContext
ctx = NodeContext(
    ...,
    skills=skill_names,           # ← skill 名称列表
    skill_contents=loaded_skills,  # ← SkillContent 对象映射
)
```

#### **阶段 2：Handler 获取 Skills Prompt**

```python
# handler.py execute() 方法（首次调用）
skills_prompt = ""
if hasattr(ctx, 'get_skills_prompt'):
    skills_prompt = ctx.get_skills_prompt()  # ← 只包含 SKILL.md

    if skills_prompt:
        logger.info(f"Skills loaded: {', '.join(ctx.skills)}")

# 传递给 Agent
agent_gen = agent.run(
    user_goal=user_goal,
    node_instruction=node_instruction,
    initial_snapshot=initial_snapshot,
    skills_prompt=skills_prompt,  # ← 传递 skills
    ...
)
```

```python
# handler.py _handle_execution_callback() 方法（执行回调）
skills_prompt = ""
if hasattr(ctx, 'get_skills_prompt'):
    skills_prompt = ctx.get_skills_prompt()  # ← 同样获取 skills

# 传递给单步决策
context = AgentContext(
    user_goal=user_goal,
    node_instruction=node_instruction,
    current_snapshot=new_snapshot,
    skills_prompt=skills_prompt,  # ← 传递 skills
    ...
)

async for event in agent.step_streaming(context, log_dir):
    ...
```

#### **阶段 3：Agent 使用 Skills**

```python
# office_agent/models.py AgentContext.to_prompt()
def to_prompt(self, app_type: OfficeAppType) -> str:
    lines = []
    # 1. User goal
    # 2. Node instruction
    # 3. Current Excel state
    # 4. Attached files
    # 5. Workflow progress
    return "\n".join(lines)  # ← 不包含 skills
```

```python
# office_agent/base_planner.py OfficePlanner._build_user_prompt()
def _build_user_prompt(self, context: AgentContext) -> str:
    context_text = context.to_prompt(self.config.app_type)

    user_prompt = f"""{context_text}

## Your Task
Complete the "Current Node Instruction" shown above.

## Response Format
...
"""

    # ⚠️ 关键：Skills 追加在最后（KV Cache 友好）
    if context.skills_prompt:
        user_prompt += f"\n\n{context.skills_prompt}\n"

    return user_prompt
```

**Skills Prompt 格式**（由 `NodeContext.get_skills_prompt()` 生成）：

```markdown
# Available Skills

The following skills are available. Each skill provides guidance and references to additional resources.
If you need to access scripts or detailed documentation mentioned in the skills, use the read_file tool.

## Skill: Excel Charting

**Base Directory**: `D:\...\test_skill\.agent\skills\excel-charting`
**Context**: powershell

# Excel Charting Guide

Use PowerShell COM automation to create, configure, and format charts in Excel.

## Supported Chart Types
...

## Reference Code
For complete examples, see:
- `scripts/chart_examples.py` - Full charting examples

You can read this file using the `read_file` tool with the path provided in the base directory above.
```

**AI 使用流程**：
1. AI 看到 `# Available Skills` → 知道有 Excel Charting skill
2. AI 读到 `scripts/chart_examples.py` → 知道有参考代码
3. AI 需要时，构造路径：`{base_dir}/scripts/chart_examples.py`
4. AI 调用 `read_file` tool 读取完整代码
5. AI 参考代码示例生成 PowerShell 代码

---

### 3. **事件流**

Handler 通过 `yield` 向 FlowProcessor 发送事件，FlowProcessor 通过 SSE 向前端转发：

| 事件类型 | 触发时机 | 前端行为 |
|---------|---------|---------|
| **node_start** | 节点开始执行 | 显示节点卡片 |
| **cua_start** | Agent 开始新的步骤 | 创建推理卡片 |
| **cua_delta** | Agent 流式推理 | 实时显示思考过程 |
| **planner_complete** | Planner 完成规划 | 显示规划结果 |
| **tool_call** | 需要执行代码 | 发送到 Backend 执行 |
| **cua_end** | 步骤完成 | 关闭推理卡片 |
| **NodeCompleteEvent** | 节点完成/暂停 | 推进流程或等待 |
| **ErrorEvent** | 发生错误 | 显示错误信息 |

---

### 4. **Snapshot 处理**

**首次调用**（无 Snapshot）：
```python
if not initial_snapshot:
    # 发送获取 Snapshot 的 PowerShell 代码
    async for event in self._emit_get_snapshot_request(ctx, cua_id):
        yield event
    return  # ← 暂停，等待执行
```

**执行回调**（有 Snapshot）：
```python
if execution_result and not initial_snapshot:
    snapshot_data = execution_result.get("snapshot")
    if snapshot_data:
        initial_snapshot = sheet_snapshot_from_dict(snapshot_data)
```

**Snapshot 来源**（按优先级）：
1. `execution_result.snapshot` - Backend 执行后返回
2. `node_state.snapshot.workbook_info` - 前端附带的快照
3. `node_state.snapshot.excel_data` - 嵌套结构
4. `node_state.excel_data` - 直接结构

---

### 5. **决策循环**

**首次调用**（多步循环）：
```python
agent_gen = agent.run(
    user_goal=user_goal,
    node_instruction=node_instruction,
    initial_snapshot=initial_snapshot,
    max_steps=10,  # ← 最多 10 步
    skills_prompt=skills_prompt,
)

async for event in agent_gen:
    if event["type"] == "wait_for_execution":
        # 暂停，等待后端执行
        yield NodeCompleteEvent(is_node_completed=False, ...)
        return
    elif event["type"] == "task_completed":
        # 任务完成
        yield NodeCompleteEvent(is_node_completed=True, ...)
        return
```

**执行回调**（单步决策）：
```python
async for event in agent.step_streaming(context, log_dir):
    if event["type"] == "step_complete":
        step = event["step"]

        if step.is_completed:
            # 任务完成
            yield NodeCompleteEvent(is_node_completed=True, ...)
            return
        else:
            # 继续执行
            yield tool_call(step.action.code)
            yield NodeCompleteEvent(is_node_completed=False, ...)
            return
```

**区别**：
- `agent.run()` - 多步自动循环，遇到 `execute_code` 时暂停
- `agent.step_streaming()` - 单步决策，每次只规划一个动作

---

## 典型执行序列示例

### **场景：创建柱状图（带 Skills）**

**Workflow 配置**：
```json
{
  "nodes": [{
    "id": "excel_1",
    "type": "computer-use-excel",
    "data": {
      "instruction": "Create a column chart using data in A1:C6",
      "skills": ["excel-charting"],
      "skill_folder": "useit_ai_run/.../test_skill"
    }
  }]
}
```

#### **第 1 次调用（首次）**

```
FlowProcessor.step()
  → Handler.execute(ctx)
    → 提取 Snapshot: 无
    → 发送获取 Snapshot 的代码
    → Yield tool_call(get_snapshot_code)
    → Yield NodeCompleteEvent(waiting_for_execution=true)
  ← 返回，等待 Backend 执行

Backend 执行 PowerShell 代码
  → 读取 Excel 工作簿状态
  → 返回 execution_result { snapshot: {...} }
```

#### **第 2 次调用（回调 - 获取到 Snapshot）**

```
FlowProcessor.step(execution_result)
  → Handler.execute(ctx)
    → 检测到 execution_result
    → 提取 Snapshot 成功
    → 加载 Skills: excel-charting
    → 获取 skills_prompt (包含 SKILL.md)
    → 创建 Agent
    → 准备 AgentContext { skills_prompt: "..." }
    → agent.step_streaming(context)
      → Planner 看到 skills_prompt 中的 Excel Charting Guide
      → 决定读取 scripts/chart_examples.py
      → 生成 PowerShell 代码（读取文件）
      → Yield tool_call(read_file_code)
    → Yield NodeCompleteEvent(waiting_for_execution=true)
  ← 返回，等待 Backend 执行
```

#### **第 3 次调用（回调 - 读取参考代码）**

```
FlowProcessor.step(execution_result)
  → Handler.execute(ctx)
    → 检测到 execution_result
    → 加载 Skills
    → agent.step_streaming(context)
      → Planner 看到参考代码内容
      → 根据参考代码生成创建图表的 PowerShell
      → Yield tool_call(create_chart_code)
    → Yield NodeCompleteEvent(waiting_for_execution=true)
  ← 返回，等待 Backend 执行
```

#### **第 4 次调用（回调 - 图表已创建）**

```
FlowProcessor.step(execution_result)
  → Handler.execute(ctx)
    → 检测到 execution_result (success=true)
    → agent.step_streaming(context)
      → Planner 看到图表创建成功
      → 决定任务完成
      → Yield step_complete(is_completed=true)
    → Yield NodeCompleteEvent(is_completed=true)
  ← 返回，节点完成
```

---

## 代码位置索引

| 组件 | 文件路径 |
|------|---------|
| **Handler** | `excel_v2/handler.py` |
| **Agent** | `office_agent/base_agent.py` |
| **Planner** | `office_agent/base_planner.py` |
| **Models** | `excel_v2/models.py`, `office_agent/models.py` |
| **Skills Loader** | `useit_ai_run/skills/skill_loader.py` |
| **NodeContext** | `useit_ai_run/node_handler/base_v2.py` |
| **FlowProcessor** | `useit_ai_run/workflow_management/flow_processor.py` |

---

## Skills 相关日志示例

```log
[step] Using custom skill folder: D:\...\test_skill
[step] Loading skill: excel-charting
[step] ✓ Skill loaded: excel-charting
  Base directory: D:\...\test_skill\.agent\skills\excel-charting
  (SKILL.md only. Other files available for AI to read.)

[ExcelNodeHandlerV2] ✓ Skills loaded: excel-charting
  (SKILL.md content will be added to prompt)
  (Other skill files available for AI to read via read_file tool)

[Planner] Parsed - Thinking: 150 chars, Action: execute_code, Code: 450 chars
```

---

## 总结

**ExcelNodeHandlerV2 的核心职责**：
1. ✅ 实现 `BaseNodeHandlerV2` 接口（统一的 `execute()` 方法）
2. ✅ 提取和转发 Snapshot
3. ✅ 协调 Agent 决策循环（首次多步 / 回调单步）
4. ✅ 转发事件流（streaming events）
5. ✅ 管理暂停/恢复状态（`handler_result`）
6. ✅ 集成 Skills 系统（自动获取 `skills_prompt`）

**Skills 系统的价值**：
- 📚 提供领域知识（图表类型、API 参考）
- 📖 按需加载（只加载 SKILL.md，其他文件 AI 按需读取）
- ⚡ KV Cache 友好（Skills 追加在 prompt 最后）
- 🔧 易扩展（未来可添加更多 skills）

**设计优势**：
- 🎯 单一职责：Handler 只做桥接，不做决策
- 🔄 异步流式：实时显示推理过程
- 💾 状态管理：完整的暂停/恢复机制
- 📊 事件驱动：统一的事件格式
