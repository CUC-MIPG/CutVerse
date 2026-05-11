# Excel 双模式执行 + Lazy Load 设计方案

## 概述

本方案实现以下功能：
1. **Lazy Load 机制** - 按需加载 Skills 和默认参考文档
2. **双模式执行** - 支持直接代码执行和脚本调用两种方式
3. **脚本管理** - Backend 管理脚本内容，前端只负责执行

---

## 一、执行模式对比

### 模式 1：直接代码执行（Direct Code Execution）

**流程**：
```
AI → 生成完整 PowerShell 代码 → Backend → 前端执行
```

**示例**：
```json
{
  "Action": "execute_code",
  "Title": "Create column chart",
  "Code": "$excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application'); $ws = $excel.ActiveSheet; $chart = $ws.ChartObjects().Add(200, 50, 400, 300).Chart; $chart.SetSourceData($ws.Range('A1:C6')); $chart.ChartType = 51; $chart.HasTitle = $true; $chart.ChartTitle.Text = 'Monthly Sales';",
  "Language": "PowerShell",
  "MilestoneCompleted": false
}
```

**优点**：
- ✅ 灵活性高，AI 可以完全定制代码
- ✅ 适合简单、一次性的操作
- ✅ 无需预定义脚本

**缺点**：
- ❌ 代码可能冗长、重复
- ❌ 难以复用
- ❌ 错误处理不统一

---

### 模式 2：脚本调用执行（Script-Based Execution）

**流程**：
```
AI → 决定调用哪个脚本 + 参数
  ↓
Backend → 从数据库/文件存储读取脚本内容
  ↓
前端 → 收到 { script_content: "...", parameters: {...} } → 执行
```

**示例**：
```json
{
  "Action": "execute_script",
  "Title": "Create column chart",
  "ScriptPath": "scripts/create_column_chart.ps1",
  "Parameters": {
    "dataRange": "A1:C6",
    "chartTitle": "Monthly Sales",
    "chartType": "xlColumnClustered"
  },
  "MilestoneCompleted": false
}
```

**Backend 处理**：
```python
# Handler 收到 execute_script action
script_path = action["ScriptPath"]  # "scripts/create_column_chart.ps1"
parameters = action["Parameters"]   # {"dataRange": "A1:C6", ...}

# 从 skills 中读取脚本内容
script_content = read_script_from_skills(script_path)

# 发送给前端
yield {
  "type": "tool_call",
  "name": "execute_script",
  "args": {
    "script_content": script_content,  # ← 脚本的完整内容
    "parameters": parameters,           # ← 参数
    "language": "PowerShell"
  }
}
```

**前端执行**：
```javascript
// 前端收到 tool_call
const { script_content, parameters } = args;

// 构造执行命令
const psCommand = `
& {
  ${script_content}
} @parameters
`;

// 执行
executeInPowerShell(psCommand, parameters);
```

**脚本示例**（`scripts/create_column_chart.ps1`）：
```powershell
param(
    [string]$dataRange = "A1:C6",
    [string]$chartTitle = "Chart",
    [string]$chartType = "xlColumnClustered",
    [int]$left = 200,
    [int]$top = 50,
    [int]$width = 400,
    [int]$height = 300
)

try {
    # Get Excel instance
    $excel = [Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
    $ws = $excel.ActiveSheet

    # Create chart
    $chartObj = $ws.ChartObjects().Add($left, $top, $width, $height)
    $chart = $chartObj.Chart

    # Set data source
    $chart.SetSourceData($ws.Range($dataRange))

    # Set chart type (convert string to constant)
    $chartTypeValue = switch($chartType) {
        "xlColumnClustered" { 51 }
        "xlLine" { 4 }
        "xlPie" { 5 }
        "xlBarClustered" { 57 }
        default { 51 }
    }
    $chart.ChartType = $chartTypeValue

    # Set title
    $chart.HasTitle = $true
    $chart.ChartTitle.Text = $chartTitle

    Write-Host "Chart created successfully: $chartTitle"
} catch {
    Write-Host "Error creating chart: $_"
    throw
}
```

**优点**：
- ✅ 代码复用（脚本可以在多个任务中使用）
- ✅ 统一的错误处理和最佳实践
- ✅ 脚本可以版本管理、测试
- ✅ AI 只需要决定"调用哪个脚本 + 传什么参数"（降低 AI 负担）
- ✅ 脚本内容由 Backend 管理（集中式管理）

**缺点**：
- ⚠️ 需要预定义脚本库
- ⚠️ 不够灵活（只能做脚本支持的操作）

---

## 二、Lazy Load 架构

### 2.1 三层 Lazy Load 体系

```
Layer 1: SKILL.md（自动加载）
  ├─ 概览、快速入门
  └─ 引用 Layer 2 和 Layer 3

Layer 2: 默认参考文档（可选加载）
  └─ DEFALUT_SKILL_REFERENCE_PROMPT
      - 通用的 Excel COM API 参考
      - 所有 Excel node 共享

Layer 3: Skill 脚本和详细文档（按需加载）
  ├─ scripts/create_column_chart.ps1
  ├─ scripts/apply_pivot_table.ps1
  └─ references/advanced_formatting.md
```

### 2.2 AI 的决策流程

```mermaid
graph TD
    Start[AI 收到任务] --> CheckSkill{有 SKILL.md?}

    CheckSkill -->|是| ReadSkill[读取 SKILL.md 概览]
    CheckSkill -->|否| NeedRef{需要 COM 参考?}

    ReadSkill --> NeedDetail{需要详细示例?}

    NeedDetail -->|是| Decision1{决定方式}
    Decision1 -->|read_file| ReadFile[Action: read_file<br/>读取脚本/文档]
    Decision1 -->|execute_script| ExecScript[Action: execute_script<br/>调用预定义脚本]

    NeedDetail -->|否| DirectCode[Action: execute_code<br/>直接写代码]

    NeedRef -->|是| LoadRef[Action: read_file<br/>FilePath: __default_reference__]
    NeedRef -->|否| DirectCode

    ReadFile --> NextStep[下次调用<br/>文件内容已加载]
    LoadRef --> NextStep

    NextStep --> FinalDecision{决定执行方式}
    FinalDecision -->|直接代码| DirectCode
    FinalDecision -->|调用脚本| ExecScript

    DirectCode --> Execute[Backend 转发代码]
    ExecScript --> FetchScript[Backend 读取脚本内容]
    FetchScript --> Execute

    Execute --> Done[前端执行]
```

### 2.3 Action 类型定义

| Action | 用途 | 参数 | Backend 行为 |
|--------|------|------|-------------|
| **read_file** | 读取 skill 中的文件 | `FilePath` | 读取文件内容，保存到 `read_files_content` |
| **read_default_reference** | 读取默认 COM 参考 | 无 | 加载 `DEFALUT_SKILL_REFERENCE_PROMPT` |
| **execute_code** | 直接执行代码 | `Code`, `Language` | 转发到前端执行 |
| **execute_script** | 调用预定义脚本 | `ScriptPath`, `Parameters` | 读取脚本内容 + 参数，发送到前端 |
| **stop** | 任务完成 | 无 | 标记节点完成 |

---

## 三、Prompt 设计

### 3.1 修改后的 EXCEL_SYSTEM_PROMPT

```python
EXCEL_SYSTEM_PROMPT = """You are an Excel automation expert. Your job is to analyze the current spreadsheet state and decide the next action.

## Input Structure

You will receive:
1. **User's Overall Goal** (Context Only)
2. **Current Node Instruction** (YOUR GOAL)
3. **Current Application State**
4. **Workflow Progress**

## Available Actions

### 1. read_file
Read a file from skills for detailed examples or documentation.

**When to use**:
- You see a skill mentioning "see scripts/xxx.ps1 for examples"
- You need detailed code templates before implementing
- You want to understand how to use a complex feature

**Example**:
```json
{
  "Action": "read_file",
  "FilePath": "scripts/create_column_chart.ps1",
  "Title": "Read chart creation script"
}
```

### 2. read_default_reference
Load the default Excel COM API reference (only if you need basic COM knowledge and no skills are provided).

**When to use**:
- You need to know basic Excel COM operations
- No specific skills are loaded
- You need a quick reference for common tasks

**Example**:
```json
{
  "Action": "read_default_reference",
  "Title": "Load COM reference"
}
```

### 3. execute_code
Write and execute PowerShell code directly.

**When to use**:
- Simple, one-time operations
- Custom logic not covered by predefined scripts
- You already know the exact code to write

**Example**:
```json
{
  "Action": "execute_code",
  "Code": "$excel = ...; $ws = ...; ...",
  "Language": "PowerShell",
  "Title": "Set cell values"
}
```

### 4. execute_script
Call a predefined script from skills with parameters.

**When to use**:
- You read a script file and want to use it
- The skill provides reusable scripts
- You know which script to call and what parameters to pass

**Example**:
```json
{
  "Action": "execute_script",
  "ScriptPath": "scripts/create_column_chart.ps1",
  "Parameters": {
    "dataRange": "A1:C6",
    "chartTitle": "Monthly Sales",
    "chartType": "xlColumnClustered"
  },
  "Title": "Create column chart"
}
```

**Important**:
- ScriptPath must match a file you previously read via `read_file`
- Parameters should match the script's param() definition
- The system will fetch the script content and send it to the client

### 5. stop
Mark the task as completed.

**Example**:
```json
{
  "Action": "stop",
  "MilestoneCompleted": true,
  "node_completion_summary": "Task completed successfully"
}
```

## Decision Strategy

**Recommended workflow**:
1. Check if skills are available (look for "## Available Skills" section)
2. If yes:
   - Read the skill overview (SKILL.md is already loaded)
   - If you need detailed examples: `read_file` to get scripts/docs
   - Decide: `execute_script` (if script fits) or `execute_code` (if custom logic needed)
3. If no skills:
   - If you need basic COM reference: `read_default_reference`
   - Otherwise: `execute_code` directly

## CRITICAL BOUNDARIES

- **Current Node Instruction is your ONLY goal**
- Complete it and mark MilestoneCompleted=true
- Do NOT try to complete the entire User's Overall Goal
- Look at [-->] marker in Workflow Progress to confirm your current node

## FILE PATH HANDLING

**CRITICAL**: When opening workbooks, ALWAYS check User's Overall Goal for the target file path!
"""
```

### 3.2 修改后的 EXCEL_USER_PROMPT_TEMPLATE

```python
EXCEL_USER_PROMPT_TEMPLATE = """{context}

## Your Task

Complete the "Current Node Instruction" shown above. That is your ONLY goal.

## Response Format

First, think freely in a <thinking> block. Then output your decision as JSON.

<thinking>
Think step by step here. You should:
1. If there was a previous step, evaluate its result
2. Observe the current spreadsheet state
3. **Check if you need more information**:
   - Do you see skills with useful scripts? → consider read_file or execute_script
   - Do you need basic COM reference? → consider read_default_reference
   - Can you write the code directly? → use execute_code
4. Reason about what needs to be done next
5. Decide which action to take
</thinking>

```json
{{
  "Action": "read_file | read_default_reference | execute_code | execute_script | stop",
  "Title": "Short title (max 5 words)",

  // If Action == "read_file":
  "FilePath": "scripts/xxx.ps1",

  // If Action == "execute_code":
  "Code": "PowerShell code here",
  "Language": "PowerShell",

  // If Action == "execute_script":
  "ScriptPath": "scripts/xxx.ps1",
  "Parameters": {{
    "param1": "value1",
    "param2": "value2"
  }},

  "MilestoneCompleted": false,
  "node_completion_summary": null
}}
```

## CRITICAL RULES

1. **read_file first if you need details** - Don't guess, read the actual script
2. **execute_script for reusable operations** - Use predefined scripts when available
3. **execute_code for custom logic** - Write code only when scripts don't fit
4. **NEVER set MilestoneCompleted=true if Action is not stop!**
5. All output must be in English

Now think and respond."""
```

---

## 四、实现细节

### 4.1 Handler 修改（`excel_v2/handler.py`）

#### **处理 `read_default_reference` action**

```python
async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
    ...

    async for event in agent_gen:
        event_type = event.get("type", "")

        # ... 现有事件处理 ...

        elif event_type == "tool_call":
            action_type = event.get("name", "execute_code")
            action_args = event.get("args", {})

            # ===== 新增：处理 read_default_reference =====
            if action_type == "read_default_reference":
                async for ref_event in self._handle_read_default_reference(ctx):
                    yield ref_event
                return  # 暂停，等待下次调用

            # ===== 新增：处理 read_file =====
            elif action_type == "read_file":
                async for read_event in self._handle_read_file(
                    ctx, action_args, current_planner_content
                ):
                    yield read_event
                return

            # ===== 新增：处理 execute_script =====
            elif action_type == "execute_script":
                async for script_event in self._handle_execute_script(
                    ctx, action_args, current_planner_content
                ):
                    yield script_event
                return

            # 原有的 execute_code 处理
            elif action_type == "execute_code":
                # ... 现有逻辑 ...
```

#### **`_handle_read_default_reference` 实现**

```python
async def _handle_read_default_reference(
    self,
    ctx: V2NodeContext,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    加载默认的 Excel COM 参考文档

    流程：
    1. 从 prompts.py 读取 DEFALUT_SKILL_REFERENCE_PROMPT
    2. 保存到 node_state.read_files_content
    3. 下次调用时追加到 attached_files_content
    """
    from .prompts import DEFALUT_SKILL_REFERENCE_PROMPT

    logger.logger.info("[ExcelNodeHandlerV2] Loading default COM reference")

    # 格式化为文档块
    reference_block = f"""## Excel COM API Reference (Default)

{DEFALUT_SKILL_REFERENCE_PROMPT}
"""

    # 保存到 node_state
    prev_read_files = ctx.node_state.get("read_files_content", "")
    new_read_files = prev_read_files + "\n\n" + reference_block

    # Yield 完成事件
    yield {
        "type": "cua_end",
        "cuaId": f"{cua_id}_read_default_ref",
        "status": "completed",
        "title": "Load COM reference",
        "action": {"type": "read_default_reference"},
    }

    yield NodeCompleteEvent(
        node_id=ctx.node_id,
        node_type=ctx.node_type,
        is_node_completed=False,
        handler_result={
            "is_node_completed": False,
            "waiting_for_execution": False,  # 不需要等待，直接继续
            "read_files_content": new_read_files,
            "default_reference_loaded": True,  # 标记已加载，避免重复
        },
        action_summary="Load default Excel COM reference",
    ).to_dict()
```

#### **`_handle_read_file` 实现**（已在之前的方案中）

```python
async def _handle_read_file(
    self,
    ctx: V2NodeContext,
    action_args: Dict[str, Any],
    planner_content: Dict[str, Any],
) -> AsyncGenerator[Dict[str, Any], None]:
    """读取 skill 中的文件"""
    # ... (见前面的 SKILLS_LAZY_LOAD_SOLUTION.md)
```

#### **`_handle_execute_script` 实现**（新增）

```python
async def _handle_execute_script(
    self,
    ctx: V2NodeContext,
    action_args: Dict[str, Any],
    planner_content: Dict[str, Any],
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    处理 execute_script action

    流程：
    1. 从 skills 中读取脚本内容
    2. 提取参数
    3. 发送 tool_call 给前端（包含脚本内容 + 参数）
    """
    script_path = action_args.get("script_path", "")
    parameters = action_args.get("parameters", {})

    logger.logger.info(f"[ExcelNodeHandlerV2] execute_script: {script_path}")

    # 1. 读取脚本内容
    script_content = None

    if ctx.skill_contents:
        for skill in ctx.skill_contents.values():
            full_path = skill.get_resource_path(script_path)
            if os.path.exists(full_path):
                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        script_content = f.read()
                    logger.logger.info(
                        f"[ExcelNodeHandlerV2] ✓ Loaded script: {script_path} "
                        f"({len(script_content)} chars)"
                    )
                    break
                except Exception as e:
                    logger.logger.error(f"Failed to read script {script_path}: {e}")

    if not script_content:
        yield ErrorEvent(
            message=f"Script not found: {script_path}",
            node_id=ctx.node_id,
        ).to_dict()
        return

    # 2. 构造 tool_call
    action_title = planner_content.get("Title") or f"Execute {script_path}"

    yield {
        "type": "tool_call",
        "id": f"call_excel_script_{ctx.node_id}_{uuid.uuid4().hex[:8]}",
        "target": "excel",
        "name": "execute_script",
        "args": {
            "script_content": script_content,  # ← 脚本完整内容
            "parameters": parameters,          # ← 参数字典
            "language": "PowerShell",
            "script_path": script_path,        # ← 用于日志/调试
        },
    }

    # 3. Yield cua_end
    yield {
        "type": "cua_end",
        "cuaId": f"{cua_id}_step{step_count}",
        "status": "completed",
        "title": action_title,
        "action": {
            "type": "execute_script",
            "script_path": script_path,
            "parameters": parameters,
        },
    }

    # 4. 等待执行结果
    step_history.append({
        "step": step_count,
        "title": action_title,
        "execution_status": "pending",
    })

    yield NodeCompleteEvent(
        node_id=ctx.node_id,
        node_type=ctx.node_type,
        is_node_completed=False,
        handler_result={
            "is_node_completed": False,
            "waiting_for_execution": True,  # ← 等待前端执行
            "step": step_count,
            "cua_id": cua_id,
            "planner_content": planner_content,
            "step_history": step_history,
        },
        action_summary=action_title,
    ).to_dict()
```

### 4.2 追加已读内容到 Context

```python
# handler.py execute() 和 _handle_execution_callback() 中

# 获取附件文件内容
attached_files_content = ""
if hasattr(ctx, 'get_attached_files_content'):
    attached_files_content = await ctx.get_attached_files_content()

# ===== 追加 read_file 和 read_default_reference 的内容 =====
read_files_content = ctx.node_state.get("read_files_content", "")
if read_files_content:
    attached_files_content += "\n\n" + read_files_content

# 传递给 Agent
agent_gen = agent.run(
    ...,
    attached_files_content=attached_files_content,  # ← 包含所有已读内容
    ...
)
```

---

## 五、前端集成

### 5.1 前端收到 `execute_script` tool_call

```javascript
// Frontend handler
function handleToolCall(toolCall) {
  const { name, args } = toolCall;

  if (name === "execute_script") {
    const { script_content, parameters, language } = args;

    // 构造 PowerShell 执行命令
    const psScript = `
      # Execute script with parameters
      & {
        ${script_content}
      } @parameters
    `;

    // 执行
    return executePowerShell(psScript, parameters);
  }

  if (name === "execute_code") {
    const { code, language } = args;
    return executePowerShell(code);
  }
}

function executePowerShell(code, parameters = {}) {
  // 将参数转换为 PowerShell 语法
  const paramsStr = Object.entries(parameters)
    .map(([key, value]) => {
      if (typeof value === 'string') {
        return `-${key} "${value}"`;
      }
      return `-${key} ${value}`;
    })
    .join(' ');

  const fullCommand = parameters && Object.keys(parameters).length > 0
    ? `${code} ${paramsStr}`
    : code;

  // 执行 PowerShell
  return window.electronAPI.executePowerShell(fullCommand);
}
```

### 5.2 返回执行结果

```javascript
// 执行结果返回给 Backend
const result = await executePowerShell(...);

return {
  success: result.exitCode === 0,
  output: result.stdout,
  error: result.stderr,
  snapshot: await getExcelSnapshot()  // 获取新的 Excel 快照
};
```

---

## 六、使用示例

### 示例 1：使用 execute_script 模式

**SKILL.md**：
```markdown
---
name: Excel Charting
description: Create charts using predefined scripts
---

# Excel Charting

This skill provides ready-to-use scripts for common chart operations.

## Available Scripts

### create_column_chart.ps1
Creates a column chart from data range.

**Parameters**:
- `dataRange` (string): Data range, e.g., "A1:C6"
- `chartTitle` (string): Chart title
- `chartType` (string): Chart type, e.g., "xlColumnClustered"

**Usage**:
```json
{
  "Action": "execute_script",
  "ScriptPath": "scripts/create_column_chart.ps1",
  "Parameters": {
    "dataRange": "A1:C6",
    "chartTitle": "Sales Report"
  }
}
```

To see the full script implementation, use:
```json
{
  "Action": "read_file",
  "FilePath": "scripts/create_column_chart.ps1"
}
```
```

**执行流程**：

```
用户：Create a column chart showing Q1-Q4 sales

第 1 次调用
  → AI 看到 SKILL.md 提到 create_column_chart.ps1
  → AI 决定：read_file 先读取脚本了解细节
  → {"Action": "read_file", "FilePath": "scripts/create_column_chart.ps1"}
  → Handler 读取脚本，保存到 read_files_content
  → 自动继续（不等待执行）

第 2 次调用
  → AI 收到 prompt（包含脚本完整内容）
  → AI 看到脚本参数定义：param($dataRange, $chartTitle, $chartType)
  → AI 决定：execute_script 调用脚本
  → {
       "Action": "execute_script",
       "ScriptPath": "scripts/create_column_chart.ps1",
       "Parameters": {
         "dataRange": "A1:E5",
         "chartTitle": "Q1-Q4 Sales",
         "chartType": "xlColumnClustered"
       }
     }
  → Handler 读取脚本内容
  → 发送 tool_call: { script_content: "...", parameters: {...} }
  → 等待前端执行

第 3 次调用（执行回调）
  → 获取执行结果（success=true）
  → AI 检查新的 snapshot，看到图表已创建
  → {"Action": "stop", "MilestoneCompleted": true}
```

---

### 示例 2：使用 execute_code 模式（无 skills）

```
用户：Set cell A1 to "Hello World"

第 1 次调用
  → AI 看到没有 skills
  → AI 决定：read_default_reference 加载基本 COM 参考
  → {"Action": "read_default_reference"}
  → Handler 加载 DEFALUT_SKILL_REFERENCE_PROMPT
  → 自动继续

第 2 次调用
  → AI 收到 COM 参考文档
  → AI 看到示例：$sheet.Range("A1").Value = "Hello"
  → AI 决定：execute_code 直接写代码
  → {
       "Action": "execute_code",
       "Code": "$excel = [Runtime.InteropServices.Marshal]::GetActiveObject('Excel.Application'); $ws = $excel.ActiveSheet; $ws.Range('A1').Value = 'Hello World'; Write-Host 'Cell A1 updated';"
     }
  → 等待前端执行

第 3 次调用（执行回调）
  → 执行成功
  → AI 检查 snapshot，看到 A1 = "Hello World"
  → {"Action": "stop", "MilestoneCompleted": true}
```

---

## 七、优化建议

### 7.1 脚本缓存

避免重复读取同一个脚本：

```python
# Handler 中维护脚本缓存
_script_cache: Dict[str, str] = {}

async def _handle_execute_script(...):
    cache_key = f"{skill.base_dir}:{script_path}"

    if cache_key in _script_cache:
        script_content = _script_cache[cache_key]
    else:
        script_content = read_script_file(...)
        _script_cache[cache_key] = script_content
```

### 7.2 脚本验证

在执行前验证脚本参数：

```python
# 解析脚本的 param() 定义
def parse_script_parameters(script_content: str) -> List[str]:
    # 正则提取 param(...) 中的参数名
    match = re.search(r'param\s*\((.*?)\)', script_content, re.DOTALL)
    if match:
        params_text = match.group(1)
        # 提取 $paramName
        return re.findall(r'\$(\w+)', params_text)
    return []

# 验证 AI 提供的参数
required_params = parse_script_parameters(script_content)
provided_params = set(parameters.keys())
missing_params = set(required_params) - provided_params

if missing_params:
    logger.warning(f"Missing parameters: {missing_params}")
```

### 7.3 默认参考加载优化

只在真正需要时加载：

```python
# 在 SKILL.md 的末尾添加提示
If you need basic Excel COM API reference, use:
```json
{"Action": "read_default_reference"}
```

This will load common operations like cell access, formulas, formatting, etc.
```

---

## 八、实现优先级

### Phase 1: Core Lazy Load ✅
1. ✅ 实现 `read_file` action
2. ✅ 实现 `read_default_reference` action
3. ✅ 修改 prompts.py
4. ✅ 修改 handler.py

### Phase 2: Script Execution 🚀
1. 🚀 实现 `execute_script` action
2. 🚀 创建示例脚本库（create_chart, pivot_table 等）
3. 🚀 前端集成 execute_script

### Phase 3: Optimization 🔧
1. 🔧 脚本缓存机制
2. 🔧 参数验证
3. 🔧 脚本版本管理

---

## 九、总结

**核心价值**：

1. **Lazy Load** ✅
   - 只在需要时加载文档/脚本
   - 节省 tokens
   - 提高响应速度

2. **双模式执行** ✅
   - `execute_code` - 灵活，适合定制
   - `execute_script` - 标准化，适合复用

3. **统一管理** ✅
   - Backend 管理脚本内容
   - 版本控制、测试、审计
   - 前端只负责执行

4. **AI 友好** ✅
   - 降低 AI 负担（调用脚本 vs 写完整代码）
   - 清晰的决策流程
   - 统一的错误处理

**实现复杂度**：中等（3-5 天开发 + 测试）

**推荐顺序**：Phase 1 → Phase 2 → Phase 3
