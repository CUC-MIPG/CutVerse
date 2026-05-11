# 统一 Step API 说明

## 概述

Local Engine 的 Excel Controller 现在使用**统一的 `step()` 接口**，根据参数自动判断执行类型：

- **Mode 1: execute_code** - 执行代码字符串
- **Mode 2: execute_script** - 执行 skill 中的脚本文件

## 架构设计

### Controller 接口

```python
async def step(
    self,
    code: Optional[str] = None,              # Mode 1: 代码字符串
    skill_id: Optional[str] = None,          # Mode 2: Skill ID（默认 66666666）
    script_path: Optional[str] = None,       # Mode 2: 脚本相对路径
    parameters: Optional[Dict] = None,       # Mode 2: 脚本参数
    language: str = "PowerShell",
    timeout: int = 120,
    return_screenshot: bool = True,
    current_sheet_only: bool = True
) -> Dict[str, Any]:
```

**判断逻辑**：
- 如果提供 `code`：执行代码（execute_code）
- 如果提供 `script_path`：执行脚本（execute_script）
- 两者都不提供：抛出 ValueError

### API 端点

**POST /api/v1/excel/step**

支持两种模式的请求：

#### Mode 1: execute_code

```json
{
  "code": "$excel = ...; $excel.ActiveSheet.Cells(1,1).Value = 'Test'",
  "language": "PowerShell",
  "timeout": 120,
  "return_screenshot": true,
  "current_sheet_only": true
}
```

#### Mode 2: execute_script

```json
{
  "script_path": "scripts/create_column_chart.ps1",
  "skill_id": "66666666",
  "parameters": {
    "DataRange": "A1:B10",
    "ChartTitle": "Monthly Sales",
    "ChartLeft": 200,
    "ChartTop": 50
  },
  "language": "PowerShell",
  "timeout": 120,
  "return_screenshot": true,
  "current_sheet_only": true
}
```

## 数据流

### execute_code 流程

```
AI_Run Handler
    ↓ tool_call: execute_code
Local Engine API (/api/v1/excel/step)
    ↓ POST { code: "..." }
ExcelController.step(code="...")
    ↓ 判断：code is not None
ExcelController._execute_code_sync()
    ↓ 创建临时文件 → 执行 → 删除临时文件
返回 { execution: {...}, snapshot: {...} }
```

### execute_script 流程

```
AI_Run Handler
    ↓ tool_call: execute_script
Local Engine API (/api/v1/excel/step)
    ↓ POST { script_path: "...", parameters: {...} }
ExcelController.step(script_path="...", skill_id="66666666", parameters={...})
    ↓ 判断：script_path is not None
ExcelController._get_skill_script_path()
    ↓ 解析完整路径：D:\...\SKILLS\skill-66666666\scripts\xxx.ps1
ExcelController._build_powershell_params()
    ↓ 转换参数：{ "DataRange": "A1:B10" } → ["-DataRange", "A1:B10"]
ExcelController._execute_script_file()
    ↓ 执行脚本文件（不是临时文件）
返回 { execution: {...}, snapshot: {...} }
```

## 关键实现

### 1. Controller 统一接口

```python
async def step(self, code=None, skill_id=None, script_path=None, parameters=None, ...):
    loop = asyncio.get_running_loop()

    try:
        await loop.run_in_executor(None, self._activate_excel_window_sync)

        # 判断执行类型
        if code is not None:
            # Mode 1: execute_code
            execution_result = await loop.run_in_executor(
                None, self._execute_code_sync, code, language, timeout
            )

        elif script_path is not None:
            # Mode 2: execute_script
            script_full_path = self._get_skill_script_path(skill_id or "66666666", script_path)
            params = self._build_powershell_params(parameters) if parameters else []
            execution_result = await loop.run_in_executor(
                None, self._execute_script_file, script_full_path, params, language, timeout
            )

        else:
            raise ValueError("Must provide either 'code' or 'script_path'")

        # 获取快照
        snapshot = await loop.run_in_executor(...)

        return {"execution": execution_result, "snapshot": snapshot}
```

### 2. 脚本路径解析

```python
def _get_skill_script_path(self, skill_id: str, script_path: str) -> Path:
    """
    skill_id: "66666666"
    script_path: "scripts/create_column_chart.ps1"

    Returns: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666\scripts\create_column_chart.ps1
    """
    skill_dir = self.skills_base_dir / f"skill-{skill_id}"
    if not skill_dir.exists():
        raise FileNotFoundError(f"Skill directory not found: {skill_dir}")

    script_full_path = skill_dir / script_path
    if not script_full_path.exists():
        raise FileNotFoundError(f"Script not found: {script_full_path}")

    return script_full_path
```

### 3. PowerShell 参数构建

```python
def _build_powershell_params(self, parameters: Dict[str, Any]) -> List[str]:
    """
    {"DataRange": "A1:C6", "ChartTitle": "Sales", "ShowMarkers": True}
    → ["-DataRange", "A1:C6", "-ChartTitle", "Sales", "-ShowMarkers", "$true"]
    """
    params = []
    for key, value in parameters.items():
        params.append(f"-{key}")
        if isinstance(value, bool):
            params.append("$true" if value else "$false")
        elif isinstance(value, str):
            params.append(f'"{value}"')
        else:
            params.append(str(value))
    return params
```

## 优势

### 1. 接口统一

- **对外只有一个方法**：`step()`
- **内部自动判断**：根据参数选择执行路径
- **向后兼容**：原有的 execute_code 调用仍然有效

### 2. 代码简洁

- 不需要维护两个公开方法（`execute_code`, `execute_script`）
- API 端点只需要一个 `/step`
- 调用方只需要知道一个接口

### 3. 规范统一

- 统一的返回格式：`{ execution: {...}, snapshot: {...} }`
- 统一的错误处理
- 统一的日志格式

## 测试示例

### 测试 execute_code

```bash
curl -X POST http://localhost:8000/api/v1/excel/step \
  -H "Content-Type: application/json" \
  -d '{
    "code": "$excel = [Runtime.InteropServices.Marshal]::GetActiveObject(\"Excel.Application\"); $excel.ActiveSheet.Cells(1,1).Value = \"Test\"; Write-Host \"Done\"",
    "language": "PowerShell"
  }'
```

### 测试 execute_script

```bash
curl -X POST http://localhost:8000/api/v1/excel/step \
  -H "Content-Type: application/json" \
  -d '{
    "script_path": "scripts/create_column_chart.ps1",
    "parameters": {
      "DataRange": "A1:B10",
      "ChartTitle": "Monthly Sales",
      "ChartLeft": 200,
      "ChartTop": 50
    }
  }'
```

## 后续扩展

如果未来需要支持更多执行模式（如 `execute_function`），只需在 `step()` 中添加新的判断分支：

```python
async def step(self, code=None, script_path=None, function_name=None, ...):
    if code is not None:
        # Mode 1: execute_code
        ...
    elif script_path is not None:
        # Mode 2: execute_script
        ...
    elif function_name is not None:
        # Mode 3: execute_function（未来扩展）
        ...
    else:
        raise ValueError("...")
```

## 总结

- ✅ 统一接口：`step()` 方法支持多种执行模式
- ✅ 自动判断：根据参数自动选择执行路径
- ✅ 向后兼容：原有代码无需修改
- ✅ 易于扩展：新增模式只需添加分支判断
- ✅ 代码简洁：减少重复代码，提高可维护性
