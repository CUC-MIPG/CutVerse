# Dual Mode 兼容性方案（最小修改）

## 目标

在保留现有 `execute_code` 功能的基础上，新增 `execute_script` 功能，做最小修改。

---

## 双模式对比

### Mode 1: execute_code（现有功能，保持不变）

**用途**：AI 生成完整的 PowerShell 代码并执行

**数据流**：
```
AI → generate code → Handler → tool_call(execute_code) → Local Engine.step(code) → Execute
```

**现有实现**：
- **Prompt**: `prompts.py` 中的 `execute_code` action
- **Handler**: `handler.py` 中的 `tool_call` 事件处理（execute_code）
- **Local Engine**: `controller.py` 中的 `step(code, language)` 方法

**保持不变**：✅

---

### Mode 2: execute_script（新功能）

**用途**：AI 选择预写的脚本文件并传递参数

**数据流**：
```
AI → choose script + params → Handler → tool_call(execute_script) → Local Engine.execute_script() → Execute
```

**新增实现**：
- **Prompt**: `prompts.py` 中的 `execute_script` action（已添加）
- **Handler**: `handler.py` 中的 `tool_call` 事件处理（execute_script）（已添加）
- **Local Engine**: `controller.py` 中的 `execute_script()` 方法（**需新增**）

---

## 修改清单

### 1. Local Engine Controller（新增方法，不修改现有）

#### 文件：`engineering_agent/local_engine/controllers/excel/controller.py`

#### 现有方法（保持不变）✅

```python
# ===== 现有功能，不修改 =====

async def step(
    self,
    code: str,
    language: str = "PowerShell",
    timeout: int = 120,
    return_screenshot: bool = True,
    current_sheet_only: bool = True
) -> Dict[str, Any]:
    """
    执行代码并返回更新后的快照

    【现有功能，保持不变】
    """
    # 现有实现保持不变
    ...
```

#### 新增方法 ✅

```python
# ===== 新增功能 =====

def __init__(self, skills_base_dir: Optional[str] = None):
    """
    初始化 ExcelController

    Args:
        skills_base_dir: Skills 基础目录（默认：AI_Run/SKILLS）
    """
    # 新增：Skills 目录配置
    if skills_base_dir:
        self.skills_base_dir = Path(skills_base_dir)
    else:
        # 默认路径：AI_Run/SKILLS
        # 从 local_engine/controllers/excel/ 向上找到 AI_Run/
        current_file = Path(__file__)  # .../local_engine/controllers/excel/controller.py
        local_engine_root = current_file.parent.parent.parent  # .../local_engine/
        ai_run_root = local_engine_root.parent / "AI_Run"  # .../AI_Run/
        self.skills_base_dir = ai_run_root / "SKILLS"

    logger.info(f"[ExcelController] Skills base directory: {self.skills_base_dir}")


async def execute_script(
    self,
    skill_id: str,
    script_path: str,
    parameters: Dict[str, Any],
    language: str = "PowerShell",
    timeout: int = 120,
    return_screenshot: bool = True,
    current_sheet_only: bool = True
) -> Dict[str, Any]:
    """
    执行 skill 中的脚本（新增功能）

    Args:
        skill_id: Skill ID (e.g., "66666666")
        script_path: 脚本相对路径 (e.g., "scripts/create_column_chart.ps1")
        parameters: 脚本参数字典
        language: "PowerShell" 或 "Python"
        timeout: 超时时间（秒）
        return_screenshot: 是否返回截图
        current_sheet_only: 快照是否只返回当前工作表内容

    Returns:
        {
            "execution": {...},
            "snapshot": {...}
        }
    """
    loop = asyncio.get_running_loop()

    try:
        # 1. 获取脚本完整路径
        script_full_path = self._get_skill_script_path(skill_id, script_path)

        # 2. 构建参数列表
        if language.lower() == "powershell":
            params = self._build_powershell_params(parameters)
        else:
            params = []

        # 3. 激活 Excel 窗口
        await loop.run_in_executor(None, self._activate_excel_window_sync)

        # 4. 执行脚本文件
        execution_result = await loop.run_in_executor(
            None,
            self._execute_script_file,
            script_full_path,
            params,
            language,
            timeout
        )

        # 5. 获取更新后的快照
        snapshot = await loop.run_in_executor(
            None,
            self._get_snapshot_sync,
            True,
            return_screenshot,
            None,
            None,
            current_sheet_only
        )

        return {
            "execution": execution_result,
            "snapshot": snapshot
        }

    except FileNotFoundError as e:
        logger.error(f"[ExcelController] Script not found: {e}")
        return {
            "execution": {
                "success": False,
                "output": "",
                "error": str(e),
                "return_code": -1,
                "error_code": "SCRIPT_NOT_FOUND"
            },
            "snapshot": None
        }
    except Exception as e:
        logger.error(f"[ExcelController] execute_script failed: {e}", exc_info=True)
        return {
            "execution": {
                "success": False,
                "output": "",
                "error": str(e),
                "return_code": -1
            },
            "snapshot": None
        }


def _get_skill_script_path(self, skill_id: str, script_path: str) -> Path:
    """
    获取 skill 脚本的完整路径

    Args:
        skill_id: "66666666"
        script_path: "scripts/create_column_chart.ps1"

    Returns:
        Path: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666\scripts\create_column_chart.ps1

    Raises:
        FileNotFoundError: 如果 skill 目录或脚本文件不存在
    """
    # 构建 skill 目录路径
    skill_dir = self.skills_base_dir / f"skill-{skill_id}"

    if not skill_dir.exists():
        raise FileNotFoundError(f"Skill directory not found: {skill_dir}")

    # 构建脚本完整路径
    script_full_path = skill_dir / script_path

    if not script_full_path.exists():
        raise FileNotFoundError(f"Script not found: {script_full_path}")

    logger.info(f"[ExcelController] Script resolved: {script_full_path}")
    return script_full_path


def _build_powershell_params(self, parameters: Dict[str, Any]) -> List[str]:
    """
    将参数字典转换为 PowerShell 命令行参数

    Args:
        parameters: {
            "DataRange": "A1:C6",
            "ChartTitle": "Monthly Sales",
            "ChartLeft": 200,
            "ShowMarkers": True
        }

    Returns:
        ["-DataRange", "A1:C6", "-ChartTitle", "Monthly Sales", "-ChartLeft", "200", "-ShowMarkers", "$true"]
    """
    params = []

    for key, value in parameters.items():
        params.append(f"-{key}")

        # 类型转换
        if isinstance(value, bool):
            params.append("$true" if value else "$false")
        elif isinstance(value, str):
            # 字符串用双引号包裹（处理空格）
            params.append(f'"{value}"')
        else:
            # 数字直接转字符串
            params.append(str(value))

    logger.info(f"[ExcelController] PowerShell params: {' '.join(params)}")
    return params


def _execute_script_file(
    self,
    script_path: Path,
    params: List[str],
    language: str,
    timeout: int
) -> Dict[str, Any]:
    """
    执行脚本文件（已存在的文件，不是临时代码）

    与 _execute_code_sync 的区别：
    - _execute_code_sync: 接收代码字符串，创建临时文件执行
    - _execute_script_file: 接收已存在的文件路径，直接执行

    Args:
        script_path: 脚本文件完整路径
        params: 命令行参数列表
        language: "PowerShell" 或 "Python"
        timeout: 超时时间

    Returns:
        {
            "success": bool,
            "output": str,
            "error": str or None,
            "return_code": int
        }
    """
    try:
        # 构建命令
        if language.lower() == "powershell":
            cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script_path)] + params
        else:
            cmd = ["python", str(script_path)] + params

        logger.info(f"[ExcelController] Executing: {' '.join(cmd)}")

        # 执行命令
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding='utf-8',
            errors='replace'
        )

        if result.returncode == 0:
            logger.info("[ExcelController] Script execution successful")
            return {
                "success": True,
                "output": result.stdout,
                "error": None,
                "return_code": result.returncode
            }
        else:
            logger.error(f"[ExcelController] Script execution failed: {result.stderr}")
            return {
                "success": False,
                "output": result.stdout,
                "error": result.stderr,
                "return_code": result.returncode
            }

    except subprocess.TimeoutExpired:
        logger.error(f"[ExcelController] Script execution timeout after {timeout}s")
        return {
            "success": False,
            "output": "",
            "error": f"Execution timeout after {timeout} seconds",
            "return_code": -1
        }
    except Exception as e:
        logger.error(f"[ExcelController] Script execution error: {e}", exc_info=True)
        return {
            "success": False,
            "output": "",
            "error": str(e),
            "return_code": -1
        }
```

---

### 2. AI_Run Handler（修改 tool_call 处理逻辑）

#### 文件：`AI_Run/useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/handler.py`

#### 现有代码（execute_code）

```python
# handler.py 中的 execute() 方法

elif event_type == "tool_call":
    action_type = event.get("name", "execute_code")
    action_args = event.get("args", {})

    # ===== 处理 read_default_reference action =====
    if action_type == "read_default_reference":
        async for read_event in self._handle_read_default_reference(...):
            yield read_event
        return

    # ===== 处理 read_file action =====
    elif action_type == "read_file":
        async for read_event in self._handle_read_file(...):
            yield read_event
        return

    # ===== 处理 execute_script action =====【新增】
    elif action_type == "execute_script":
        async for script_event in self._handle_execute_script(...):
            yield script_event
        # execute_script 需要等待执行结果，继续往下走
        # 注意：不要 return，让代码继续执行到 wait_for_execution

    # ===== 原有的 execute_code 处理 =====【保持不变】
    action_dict = {"type": action_type, **action_args}
    action_title = current_planner_content.get("Title") or "Execute code"

    # 只有 execute_code 才需要 yield tool_call
    if action_type == "execute_code":
        yield event

        yield {
            "type": "cua_end",
            "cuaId": f"{cua_id}_step{step_count}",
            "status": "completed",
            "title": action_title,
            "action": action_dict,
        }
```

#### 修改后的 `_handle_execute_script()`

**简化版**（移除同步逻辑，直接发送 tool_call）：

```python
async def _handle_execute_script(
    self,
    ctx: V2NodeContext,
    action_args: Dict[str, Any],
    cua_id: str,
    planner_content: Dict[str, Any],
    step_count: int,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    处理 execute_script action (Mode 2: Script-based execution)

    简化流程（共享目录，无需同步）：
    1. 确定 skill_id
    2. 发送 execute_script tool_call
    3. 等待执行结果（由 wait_for_execution 处理）
    """
    script_path = action_args.get("ScriptPath", "")
    parameters = action_args.get("Parameters", {})
    skill_id = action_args.get("skill_id")  # AI 可能直接提供

    logger.logger.info(f"[ExcelNodeHandlerV2] execute_script: {script_path} with params: {parameters}")

    # 1. 确定 skill_id（如果 AI 没有提供）
    if not skill_id:
        if hasattr(ctx, 'skill_contents') and ctx.skill_contents:
            # 从 skill_contents 中查找包含该脚本的 skill
            import os
            for sid, skill in ctx.skill_contents.items():
                resource_path = skill.get_resource_path(script_path)
                if os.path.exists(resource_path):
                    skill_id = sid
                    break

        if not skill_id:
            # 默认使用测试 skill_id
            skill_id = "66666666"
            logger.logger.warning(f"[ExcelNodeHandlerV2] Cannot determine skill_id, using default: {skill_id}")

    logger.logger.info(f"[ExcelNodeHandlerV2] Using skill_id: {skill_id}")

    # 2. 发送 execute_script tool_call
    action_title = planner_content.get("Title") or f"Execute {script_path}"

    tool_call_args = {
        "skill_id": skill_id,
        "script_path": script_path,
        "parameters": parameters,
        "language": "PowerShell",
    }

    yield {
        "type": "tool_call",
        "id": f"call_excel_{cua_id}_step{step_count}",
        "target": "excel",
        "name": "execute_script",
        "args": tool_call_args,
    }

    yield {
        "type": "cua_end",
        "cuaId": f"{cua_id}_step{step_count}",
        "status": "completed",
        "title": action_title,
        "action": {
            "type": "execute_script",
            "skill_id": skill_id,
            "script_path": script_path,
            "parameters": parameters,
        },
    }
```

---

### 3. 前端路由（Local Engine 入口）

#### 文件：`engineering_agent/local_engine/main.py` 或 API 路由

#### 现有路由（保持不变）

```python
# ===== 现有路由，保持不变 =====

@app.post("/excel/step")
async def excel_step(request: ExcelStepRequest):
    """
    执行代码（Mode 1）

    【现有功能，保持不变】
    """
    result = await excel_controller.step(
        code=request.code,
        language=request.language,
        timeout=request.timeout,
        return_screenshot=request.return_screenshot,
        current_sheet_only=request.current_sheet_only
    )
    return result
```

#### 新增路由

```python
# ===== 新增路由 =====

@app.post("/excel/execute_script")
async def excel_execute_script(request: ExcelExecuteScriptRequest):
    """
    执行 skill 脚本（Mode 2）

    【新增功能】
    """
    result = await excel_controller.execute_script(
        skill_id=request.skill_id,
        script_path=request.script_path,
        parameters=request.parameters,
        language=request.language,
        timeout=request.timeout,
        return_screenshot=request.return_screenshot,
        current_sheet_only=request.current_sheet_only
    )
    return result


# 请求模型
class ExcelExecuteScriptRequest(BaseModel):
    skill_id: str
    script_path: str
    parameters: Dict[str, Any]
    language: str = "PowerShell"
    timeout: int = 120
    return_screenshot: bool = True
    current_sheet_only: bool = True
```

---

## 完整数据流对比

### Mode 1: execute_code（现有）

```
┌─────────────────────────────────────────────────────────────────┐
│ Planner: {"Action": "execute_code", "Code": "..."}             │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ├─ Handler: tool_call(execute_code)
                              │    args: {"code": "...", "language": "PowerShell"}
                              │
                              ├─ Frontend: POST /excel/step
                              │
                              └─ Local Engine: controller.step(code, language)
                                   │
                                   ├─ _execute_code_sync()
                                   │    → 创建临时文件
                                   │    → powershell -File temp.ps1
                                   │
                                   ├─ _get_snapshot_sync()
                                   │
                                   └─ Return {execution, snapshot}
```

### Mode 2: execute_script（新增）

```
┌─────────────────────────────────────────────────────────────────┐
│ Planner: {"Action": "execute_script", "ScriptPath": "...",     │
│           "Parameters": {...}}                                  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ├─ Handler: tool_call(execute_script)
                              │    args: {"skill_id": "66666666",
                              │           "script_path": "scripts/create_column_chart.ps1",
                              │           "parameters": {...}}
                              │
                              ├─ Frontend: POST /excel/execute_script
                              │
                              └─ Local Engine: controller.execute_script(...)
                                   │
                                   ├─ _get_skill_script_path()
                                   │    → D:\...\SKILLS\skill-66666666\scripts\create_column_chart.ps1
                                   │
                                   ├─ _build_powershell_params()
                                   │    → ["-DataRange", "A1:C6", ...]
                                   │
                                   ├─ _execute_script_file()
                                   │    → powershell -File {path} -DataRange "A1:C6" ...
                                   │
                                   ├─ _get_snapshot_sync()
                                   │
                                   └─ Return {execution, snapshot}
```

---

## 关键差异总结

| 特性 | execute_code（Mode 1） | execute_script（Mode 2） |
|------|----------------------|------------------------|
| **AI 输入** | 完整代码字符串 | 脚本路径 + 参数 |
| **网络传输** | 代码全文（可能数 KB） | 脚本路径 + 参数（~1KB）✅ |
| **临时文件** | 创建临时文件 | 直接使用已存在文件 ✅ |
| **Local Engine 方法** | `step(code)` | `execute_script(skill_id, script_path, params)` |
| **优势** | 灵活，AI 可自由编写 | 快速，使用测试过的脚本 |
| **适用场景** | 简单操作、自定义逻辑 | 复杂操作、标准化任务 |

---

## 修改总结

### Local Engine Controller
- ✅ **新增** `__init__(skills_base_dir)` - 配置 Skills 目录
- ✅ **新增** `execute_script()` - 执行 skill 脚本
- ✅ **新增** `_get_skill_script_path()` - 解析脚本路径
- ✅ **新增** `_build_powershell_params()` - 构建参数
- ✅ **新增** `_execute_script_file()` - 执行脚本文件
- ✅ **保持** `step()` - 不修改

### AI_Run Handler
- ✅ **保持** execute_code 处理逻辑
- ✅ **新增** execute_script 处理逻辑（在 tool_call 事件中）
- ✅ **修改** `_handle_execute_script()` - 简化，移除同步逻辑

### 前端路由
- ✅ **保持** `/excel/step` - execute_code
- ✅ **新增** `/excel/execute_script` - execute_script

---

## 测试计划

### 1. 兼容性测试（Mode 1）

验证现有 execute_code 功能不受影响：

```python
# 测试：AI 生成代码并执行
action = {
    "Action": "execute_code",
    "Code": "$excel = ...; $excel.ActiveSheet.Cells(1,1).Value = 'Test'",
    "Language": "PowerShell"
}

# 预期：成功执行，无报错
```

### 2. 新功能测试（Mode 2）

```python
# 测试：AI 选择脚本并执行
action = {
    "Action": "execute_script",
    "ScriptPath": "scripts/create_column_chart.ps1",
    "Parameters": {
        "DataRange": "A1:C6",
        "ChartTitle": "Monthly Sales"
    }
}

# 预期：成功执行，创建图表
```

### 3. 混合场景测试

```python
# 第 1 步：execute_code - 填充数据
# 第 2 步：execute_script - 创建图表
# 第 3 步：execute_code - 格式化
```

---

## 总结

**最小修改原则**：
- ✅ Local Engine: 只新增方法，不修改现有的 `step()`
- ✅ Handler: 在 tool_call 分支中新增 execute_script 处理
- ✅ 前端: 新增路由，不影响现有路由
- ✅ 两种模式独立运行，互不影响
