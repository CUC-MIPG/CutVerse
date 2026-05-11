# Skills Lazy Load 实现方案

## 问题描述

**当前 Skills 系统设计**：
- ✅ 只加载 SKILL.md 到 prompt
- ✅ 在 SKILL.md 中引用其他文件（如 `scripts/chart_examples.py`）
- ❌ 期望 AI 使用 `read_file` tool 按需读取

**实际问题**：
- ❌ Office Agent 没有 `read_file` tool
- ❌ AI 无法主动读取 skills 中的参考文件
- ❌ Lazy load 机制无法工作

---

## 解决方案对比

### 方案 A：给 Office Agent 添加 read_file tool ✅ **推荐**

**实现思路**：
1. 在 Planner 响应格式中添加 `read_file` action
2. Handler 识别 `read_file` action，读取文件内容
3. 将文件内容追加到下次的 `AgentContext` 中

**优点**：
- ✅ 符合 Skills 设计理念（lazy load）
- ✅ 灵活性高，AI 按需读取
- ✅ 节省 tokens（只读取需要的文件）
- ✅ 未来可扩展其他 tools

**缺点**：
- ⚠️ 需要修改 Planner 响应格式
- ⚠️ 需要修改 Handler 处理逻辑
- ⚠️ 增加一次 Agent 调用（读取 → 执行）

---

### 方案 B：在 SKILL.md 中直接包含简化示例 ⚡ **简单**

**实现思路**：
1. 在 SKILL.md 中直接包含关键代码示例（简化版）
2. scripts/ 作为离线参考（开发者看，AI 不读）

**优点**：
- ✅ 无需修改代码
- ✅ 立即可用
- ✅ 简单直接

**缺点**：
- ❌ SKILL.md 可能过长（浪费 tokens）
- ❌ 无法提供完整详细的示例
- ❌ 不符合 lazy load 设计

---

### 方案 C：预加载所有 scripts 到 prompt ❌ **不推荐**

**实现思路**：
1. 修改 `SkillLoader`，加载 `scripts/` 下的所有文件
2. 全部追加到 `skills_prompt`

**优点**：
- ✅ AI 能看到所有代码
- ✅ 无需修改 Agent/Handler 逻辑

**缺点**：
- ❌ 浪费大量 tokens
- ❌ 违背 lazy load 设计
- ❌ KV Cache 失效（每次 skills 内容都不同）

---

### 方案 D：通过 PowerShell 读取文件 🔧 **曲线救国**

**实现思路**：
1. AI 生成读取文件的 PowerShell 代码
2. Backend 执行后返回文件内容
3. 下次 Agent 调用时，文件内容在 snapshot/历史中

**示例**：
```powershell
# AI 第一步生成
$skillPath = "D:\...\test_skill\.agent\skills\excel-charting\scripts\chart_examples.py"
$content = Get-Content $skillPath -Raw
Write-Host "=== FILE_CONTENT ==="
Write-Host $content
Write-Host "=== END_FILE_CONTENT ==="
```

**优点**：
- ✅ 无需修改 Agent 架构
- ✅ 利用现有的 execute_code 机制

**缺点**：
- ❌ 需要 AI 理解文件路径规则
- ❌ 增加一次执行步骤
- ❌ 文件内容混在执行输出中，不够清晰

---

## 推荐方案详细设计：方案 A

### 1. 修改 Planner 响应格式

**当前格式**：
```json
{
  "Action": "execute_code OR stop",
  "Title": "...",
  "Code": "...",
  "MilestoneCompleted": false
}
```

**新格式**：
```json
{
  "Action": "execute_code | read_file | stop",
  "Title": "...",

  // 如果 Action == "execute_code"
  "Code": "PowerShell code here",
  "Language": "PowerShell",

  // 如果 Action == "read_file"
  "FilePath": "relative/path/to/file.py",

  "MilestoneCompleted": false
}
```

### 2. 修改 OfficePlanner 系统提示

**在 `base_planner.py` 的 system prompt 或 user prompt template 中添加**：

```python
# excel_v2/prompts.py 中的 system prompt
EXCEL_SYSTEM_PROMPT = """
...

## Available Actions

You can perform the following actions:

### 1. execute_code
Generate PowerShell code to manipulate Excel.

### 2. read_file
Read a file referenced in the skills. Useful for accessing code examples or documentation.

**When to use read_file**:
- When you see a skill mentioning "see scripts/xxx.py for examples"
- When you need detailed code templates before implementing

**How to use read_file**:
```json
{
  "Action": "read_file",
  "Title": "Read chart examples",
  "FilePath": "scripts/chart_examples.py",  // relative to skill base_dir
  "MilestoneCompleted": false
}
```

### 3. stop
Mark the task as completed.

...
"""
```

**在 user prompt template 中强调**：

```python
def _build_user_prompt(self, context: AgentContext) -> str:
    ...

    user_prompt = f"""{context_text}

## Your Task
...

## Response Format

<thinking>
Think step by step here. You should:
1. If there was a previous step, evaluate its result
2. Observe the current application state
3. **Check if you need more information from skills** (use read_file if needed)
4. Reason about what needs to be done next
5. Decide: read_file, execute_code, or stop
</thinking>

```json
{{
  "Action": "read_file | execute_code | stop",
  "Title": "Short title (max 5 words)",

  // If Action is "read_file":
  "FilePath": "relative/path/from/skill/base_dir",

  // If Action is "execute_code":
  "Code": "PowerShell code here",

  "MilestoneCompleted": false
}}
```
"""

    # Skills 追加在最后
    if context.skills_prompt:
        user_prompt += f"\n\n{context.skills_prompt}\n"

    return user_prompt
```

### 3. 修改 Handler 处理逻辑

**在 `excel_v2/handler.py` 中**：

```python
async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
    ...

    async for event in agent_gen:
        event_type = event.get("type", "")

        # ... 现有事件处理 ...

        elif event_type == "tool_call":
            action_type = event.get("name", "execute_code")
            action_args = event.get("args", {})

            # ===== 新增：处理 read_file action =====
            if action_type == "read_file":
                async for read_event in self._handle_read_file(
                    ctx, action_args, current_planner_content
                ):
                    yield read_event
                return  # 暂停，等待下次调用

            # 原有的 execute_code 处理
            action_dict = {"type": action_type, **action_args}
            ...
```

**添加 `_handle_read_file` 方法**：

```python
async def _handle_read_file(
    self,
    ctx: V2NodeContext,
    action_args: Dict[str, Any],
    planner_content: Dict[str, Any],
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    处理 read_file action

    流程：
    1. 从 skills 中解析文件路径
    2. 读取文件内容
    3. 将文件内容保存到 node_state
    4. 下次 Agent 调用时，将文件内容追加到 attached_files_content
    """
    file_path = action_args.get("file_path", "")
    skill_name = action_args.get("skill_name")  # 可选：指定哪个 skill

    logger.logger.info(f"[ExcelNodeHandlerV2] read_file: {file_path}")

    # 1. 解析完整路径
    full_path = None

    if ctx.skill_contents:
        # 如果指定了 skill_name
        if skill_name and skill_name in ctx.skill_contents:
            skill = ctx.skill_contents[skill_name]
            full_path = skill.get_resource_path(file_path)
        else:
            # 尝试从所有 skills 中查找
            for skill in ctx.skill_contents.values():
                candidate_path = skill.get_resource_path(file_path)
                if os.path.exists(candidate_path):
                    full_path = candidate_path
                    break

    if not full_path or not os.path.exists(full_path):
        yield ErrorEvent(
            message=f"File not found: {file_path}",
            node_id=ctx.node_id,
        ).to_dict()
        return

    # 2. 读取文件内容
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            content = f.read(max_chars=50000)  # 限制文件大小

        logger.logger.info(
            f"[ExcelNodeHandlerV2] ✓ Read file: {file_path} ({len(content)} chars)"
        )
    except Exception as e:
        yield ErrorEvent(
            message=f"Failed to read file {file_path}: {e}",
            node_id=ctx.node_id,
        ).to_dict()
        return

    # 3. 格式化文件内容
    file_content_block = f"""## Skill Reference File: {file_path}

```
{content}
```
"""

    # 4. 保存到 node_state（用于下次调用）
    prev_read_files = ctx.node_state.get("read_files_content", "")
    new_read_files = prev_read_files + "\n\n" + file_content_block

    # 5. Yield 完成事件
    yield {
        "type": "cua_end",
        "cuaId": f"{cua_id}_read_file",
        "status": "completed",
        "title": f"Read {file_path}",
        "action": {"type": "read_file", "file_path": file_path},
    }

    yield NodeCompleteEvent(
        node_id=ctx.node_id,
        node_type=ctx.node_type,
        is_node_completed=False,
        handler_result={
            "is_node_completed": False,
            "waiting_for_execution": False,  # 不需要等待，直接继续
            "read_files_content": new_read_files,  # ← 保存读取的文件内容
        },
        action_summary=f"Read file: {file_path}",
    ).to_dict()
```

### 4. 修改 Agent 调用逻辑

**在首次调用和回调中，都需要将读取的文件内容追加到 context**：

```python
# handler.py execute() 方法
async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
    ...

    # 获取附件文件内容
    attached_files_content = ""
    if hasattr(ctx, 'get_attached_files_content'):
        attached_files_content = await ctx.get_attached_files_content()

    # ===== 新增：追加 read_file 读取的内容 =====
    read_files_content = ctx.node_state.get("read_files_content", "")
    if read_files_content:
        attached_files_content += "\n\n" + read_files_content

    # 运行 Agent
    agent_gen = agent.run(
        user_goal=user_goal,
        node_instruction=node_instruction,
        initial_snapshot=initial_snapshot,
        attached_files_content=attached_files_content,  # ← 包含 read_file 内容
        skills_prompt=skills_prompt,
        ...
    )
```

**在回调中同样处理**：

```python
async def _handle_execution_callback(...):
    ...

    # 获取附件文件内容
    attached_files_content = ""
    if hasattr(ctx, 'get_attached_files_content'):
        attached_files_content = await ctx.get_attached_files_content()

    # 追加 read_file 内容
    read_files_content = ctx.node_state.get("read_files_content", "")
    if read_files_content:
        attached_files_content += "\n\n" + read_files_content

    # 继续决策
    context = AgentContext(
        user_goal=user_goal,
        node_instruction=node_instruction,
        current_snapshot=new_snapshot,
        attached_files_content=attached_files_content,  # ← 包含 read_file 内容
        skills_prompt=skills_prompt,
        ...
    )
```

---

## 使用流程示例

### 场景：创建柱状图（使用 read_file）

**第 1 次调用**：
```
Handler.execute()
  → Agent 看到 SKILL.md 中提到 scripts/chart_examples.py
  → Planner 决策：{"Action": "read_file", "FilePath": "scripts/chart_examples.py"}
  → Handler 读取文件，保存到 node_state.read_files_content
  → Yield NodeCompleteEvent(is_completed=false, waiting_for_execution=false)
  → FlowProcessor 看到 is_completed=false，不推进，再次调用 Handler
```

**第 2 次调用**（自动继续）：
```
Handler.execute()
  → 从 node_state 获取 read_files_content
  → 追加到 attached_files_content
  → Agent 收到 prompt（包含文件内容）
  → Planner 决策：{"Action": "execute_code", "Code": "... 基于示例生成代码"}
  → Yield tool_call → 等待执行
```

**第 3 次调用**（执行回调）：
```
_handle_execution_callback()
  → 获取执行结果
  → 继续决策（read_files_content 仍然保留在 attached_files_content 中）
  → 任务完成
```

---

## 优化建议

### 1. 缓存机制
避免重复读取同一个文件：

```python
# 在 _handle_read_file 中检查
read_files_list = ctx.node_state.get("read_files_list", [])
if file_path in read_files_list:
    logger.info(f"File already read: {file_path}, skipping")
    return

read_files_list.append(file_path)
# 保存到 handler_result
```

### 2. 文件大小限制
```python
MAX_FILE_SIZE = 50000  # 50K chars ≈ 12K tokens

if len(content) > MAX_FILE_SIZE:
    content = content[:MAX_FILE_SIZE] + "\n\n[... truncated ...]"
    logger.warning(f"File {file_path} truncated to {MAX_FILE_SIZE} chars")
```

### 3. 支持通配符
```python
# AI 可以请求：{"FilePath": "scripts/*.py"}
# Handler 读取所有匹配的文件
```

---

## 实现优先级

### Phase 1：MVP ✅
1. ✅ 修改 Planner 响应格式（添加 read_file action）
2. ✅ 修改 Handler 处理 read_file
3. ✅ 将文件内容追加到 attached_files_content

### Phase 2：优化 🔧
1. 🔧 添加缓存机制（避免重复读取）
2. 🔧 添加文件大小限制
3. 🔧 改进错误处理

### Phase 3：扩展 🚀
1. 🚀 支持通配符（读取多个文件）
2. 🚀 支持其他 actions（search_docs, call_api 等）
3. 🚀 统计 read_file 使用情况

---

## 总结

**推荐方案 A 的理由**：
1. ✅ **最符合设计理念** - Lazy load，按需读取
2. ✅ **节省 tokens** - 只读取需要的文件
3. ✅ **灵活性高** - AI 自主决定何时读取
4. ✅ **可扩展性好** - 未来可添加更多 tools
5. ✅ **用户体验好** - 在 UI 中可以显示"读取参考文件"步骤

**实现复杂度**：
- ⚠️ 中等（需要修改 Planner 格式和 Handler 逻辑）
- ⏱️ 预计 1-2 天开发 + 测试

**备选方案**：
- 如果时间紧迫，可以暂时采用**方案 B**（在 SKILL.md 中直接包含简化示例）
- 未来再升级到**方案 A**
