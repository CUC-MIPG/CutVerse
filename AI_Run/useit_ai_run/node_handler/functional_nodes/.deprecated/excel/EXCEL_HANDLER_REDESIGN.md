# Excel Handler 重新设计方案

> 基于 cua_request 机制的 Excel 处理流程优化

## 📋 当前实现分析

### 当前流程（handler.py）

```
1. CUA Start
2. 从 uia_data 中获取 excel_snapshot（硬编码）
3. Planning 阶段：
   - 使用 excel_snapshot 生成代码
   - 调用 LLM
4. 发送 cua_update（包含代码）
5. 发送 tool_call 请求前端执行
6. 等待执行结果（通过 current_node_state）
7. 处理执行结果
```

### 问题

1. ❌ **硬编码的数据来源**：直接从 `uia_data["excel_snapshot"]` 获取，不灵活
2. ❌ **缺少参数规划**：没有先通过 planner 确定需要哪些数据
3. ❌ **无法动态请求**：无法根据用户指令动态请求不同的 Excel 数据

---

## 🎯 新设计方案

### 新流程（4 个阶段）

```
阶段 1: 参数规划 (Planner)
   └─ 分析用户指令
   └─ 确定需要的 Excel 数据（文件路径、工作表名称等）
   └─ 输出请求参数

阶段 2: 数据请求 (CUA Request)
   └─ yield cua_request 事件
   └─ await request_manager.wait_for_response()
   └─ 获取 Excel snapshot 数据

阶段 3: 代码生成 (Planning)
   └─ 使用获取到的 Excel 数据
   └─ 调用 LLM 生成代码
   └─ yield cua_update（包含代码）

阶段 4: 代码执行 (Execution)
   └─ yield tool_call 请求前端执行
   └─ 等待执行结果
   └─ yield 最终结果
```

---

## 🔧 详细设计

### 阶段 1: 参数规划 (Planner)

**目标**：分析用户指令，确定需要请求哪些 Excel 数据

#### 输入
- `user_instruction`: 用户指令（如 "帮我统计销售数据"）
- `node_data`: 节点配置
  - `file_path`: Excel 文件路径（可选，可从指令中提取）
  - `sheet_name`: 工作表名称（可选）
  - `table_range`: 表格范围（可选）

#### 处理逻辑
```python
async def _handle_parameter_planning_phase(
    self,
    active_node_id: str,
    user_instruction: str,
    node_data: Dict[str, Any],
    planner_model: str,
    planner_api_keys: Dict
) -> tuple[str, str, Optional[str], Optional[str]]:
    """
    阶段 1: 参数规划

    返回: (cua_id, file_path, sheet_name, table_range)
    """
    cua_id = f"excel_{active_node_id}"

    # 1. 开始参数规划
    yield {
        "type": "cua_start",
        "cuaId": cua_id,
        "step": 1,
        "title": "Excel 参数规划",
        "screenshotIndex": 0
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": f"分析用户指令：{user_instruction}",
        "kind": "planner"
    }

    # 2. 从配置或指令中提取参数
    file_path = node_data.get("file_path")
    sheet_name = node_data.get("sheet_name", "Sheet1")
    table_range = node_data.get("table_range")

    # 2.1 如果没有 file_path，尝试从用户指令中提取
    if not file_path:
        # 选项 A: 使用 LLM 提取
        # 选项 B: 使用正则表达式提取
        # 选项 C: 要求用户在配置中指定

        # 这里使用简单的启发式方法
        import re

        # 匹配常见的文件路径模式
        path_patterns = [
            r'[A-Z]:\\[^\\/:*?"<>|\r\n]+\.xlsx?',  # Windows 路径
            r'/[^/:*?"<>|\r\n]+\.xlsx?',           # Unix 路径
        ]

        for pattern in path_patterns:
            match = re.search(pattern, user_instruction)
            if match:
                file_path = match.group(0)
                break

        if file_path:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"从指令中提取到文件路径：{file_path}",
                "kind": "planner"
            }
        else:
            # 如果还是找不到，使用默认值或报错
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": "未找到文件路径，使用当前活动的 Excel 文件",
                "kind": "planner"
            }
            file_path = "ACTIVE_WORKBOOK"  # 特殊标记，表示使用当前活动的工作簿

    # 2.2 如果没有 sheet_name，尝试从指令中提取或使用默认值
    if "工作表" in user_instruction or "sheet" in user_instruction.lower():
        # 尝试提取工作表名称
        import re
        match = re.search(r'工作表["\']?([^"\']+)["\']?', user_instruction)
        if match:
            sheet_name = match.group(1)
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"从指令中提取到工作表名称：{sheet_name}",
                "kind": "planner"
            }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": f"参数规划完成 - 文件: {file_path}, 工作表: {sheet_name}",
        "kind": "planner"
    }

    yield {
        "type": "cua_end",
        "cuaId": cua_id,
        "status": "completed",
        "title": "参数规划完成"
    }

    return cua_id, file_path, sheet_name, table_range
```

#### 输出
- `file_path`: Excel 文件路径
- `sheet_name`: 工作表名称
- `table_range`: 表格范围（可选）

---

### 阶段 2: 数据请求 (CUA Request)

**目标**：使用 cua_request 机制向前端请求 Excel snapshot 数据

#### 输入
- `file_path`: Excel 文件路径
- `sheet_name`: 工作表名称
- `table_range`: 表格范围
- `max_context_tokens`: 最大上下文 token 数

#### 处理逻辑
```python
async def _handle_data_request_phase(
    self,
    active_node_id: str,
    file_path: str,
    sheet_name: str,
    table_range: Optional[str],
    max_context_tokens: int
) -> SheetSnapshot:
    """
    阶段 2: 数据请求

    使用 cua_request 向前端请求 Excel 数据

    返回: SheetSnapshot 对象
    """
    from useit_ai_run.request_manager import request_manager
    import uuid

    cua_id = f"excel_data_request_{active_node_id}"
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

    # 1. 开始数据请求阶段
    yield {
        "type": "cua_start",
        "cuaId": cua_id,
        "step": 2,
        "title": "请求 Excel 数据",
        "screenshotIndex": 0
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": f"准备请求 Excel 快照数据：{file_path}, 工作表 {sheet_name}",
        "kind": "planner"
    }

    # 2. 创建 Future（在 request_manager 中注册）
    future = request_manager.create_request(request_id)

    # 3. 发出 cua_request 事件
    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": "excel_snapshot",
        "params": {
            "file_path": file_path,
            "sheet_name": sheet_name,
            "snapshot_type": "full",  # full, partial, formulas_only
            "specific_sheet": sheet_name,
            "include_formulas": True,
            "include_charts": False,
            "include_pivot_tables": False,
            "table_range": table_range,
            "max_rows": self._calculate_max_rows(max_context_tokens)
        },
        "timeout": 60,
        "description": f"获取 Excel 文件 {file_path} 的工作表 {sheet_name} 数据"
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": "已发送数据请求，等待前端返回 Excel 快照...",
        "kind": "planner"
    }

    # 4. 等待数据返回（阻塞）
    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"收到 Excel 数据，工作簿: {excel_data.get('workbook_name', 'Unknown')}",
            "kind": "planner"
        }

        # 5. 转换为 SheetSnapshot 对象
        sheet_snapshot = self._convert_excel_data_to_snapshot(
            excel_data,
            file_path,
            sheet_name
        )

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"数据转换完成，行数: {sheet_snapshot.dimensions.get('rows', 0)}, 列数: {sheet_snapshot.dimensions.get('cols', 0)}",
            "kind": "planner"
        }

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed",
            "title": "Excel 数据获取成功"
        }

        return sheet_snapshot

    except asyncio.TimeoutError:
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "Excel 数据请求超时，使用默认配置",
            "kind": "planner"
        }

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "failed",
            "title": "Excel 数据获取超时"
        }

        # 返回默认 snapshot
        return self._create_default_snapshot(file_path, sheet_name)

    except Exception as e:
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"Excel 数据请求失败: {str(e)}，使用默认配置",
            "kind": "planner"
        }

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "failed",
            "title": f"Excel 数据获取失败: {str(e)}"
        }

        # 返回默认 snapshot
        return self._create_default_snapshot(file_path, sheet_name)

def _convert_excel_data_to_snapshot(
    self,
    excel_data: Dict[str, Any],
    file_path: str,
    sheet_name: str
) -> SheetSnapshot:
    """
    将 Local Engine 返回的 Excel 数据转换为 SheetSnapshot 对象

    excel_data 格式 (来自 Local Engine):
    {
        "workbook_name": "销售数据.xlsx",
        "sheets": [
            {
                "name": "Sheet1",
                "used_range": {"rows": 100, "columns": 10},
                "values": [[cell1, cell2, ...], [...]],
                "formulas": [[formula1, formula2, ...], [...]]
            }
        ]
    }
    """
    from .context import CellSnapshot, SheetSnapshot

    # 找到目标工作表
    target_sheet = None
    for sheet in excel_data.get("sheets", []):
        if sheet.get("name") == sheet_name:
            target_sheet = sheet
            break

    if not target_sheet:
        # 如果没找到，使用第一个工作表
        target_sheet = excel_data.get("sheets", [{}])[0]
        sheet_name = target_sheet.get("name", "Sheet1")

    # 提取数据
    values = target_sheet.get("values", [])
    formulas = target_sheet.get("formulas", [])
    used_range = target_sheet.get("used_range", {"rows": 0, "columns": 0})

    # 转换为 CellSnapshot 列表
    cell_snapshots = []
    for row_idx, row_values in enumerate(values):
        for col_idx, cell_value in enumerate(row_values):
            formula = None
            if formulas and row_idx < len(formulas) and col_idx < len(formulas[row_idx]):
                formula = formulas[row_idx][col_idx]

            cell_snapshot = CellSnapshot(
                row=row_idx + 1,
                col=col_idx + 1,
                value=cell_value,
                formula=formula,
                address=f"{self._col_to_letter(col_idx + 1)}{row_idx + 1}"
            )
            cell_snapshots.append(cell_snapshot)

    # 创建 SheetSnapshot
    sheet_snapshot = SheetSnapshot(
        excel_path=file_path,
        sheet_name=sheet_name,
        dimensions={
            "rows": used_range.get("rows", 0),
            "cols": used_range.get("columns", 0)
        },
        data=cell_snapshots,
        merged_cells=[]  # TODO: 如果 Local Engine 提供合并单元格信息，在这里解析
    )

    return sheet_snapshot

def _col_to_letter(self, col_num: int) -> str:
    """将列号转换为字母（1 -> A, 27 -> AA）"""
    result = ""
    while col_num > 0:
        col_num -= 1
        result = chr(col_num % 26 + ord('A')) + result
        col_num //= 26
    return result

def _calculate_max_rows(self, max_context_tokens: int) -> int:
    """根据 token 限制计算最大行数"""
    # 假设每行平均 10 个 token
    # 保留一些 token 给其他上下文
    return min(max_context_tokens // 10, 1000)

def _create_default_snapshot(
    self,
    file_path: str,
    sheet_name: str
) -> SheetSnapshot:
    """创建默认的空 SheetSnapshot"""
    from .context import SheetSnapshot

    return SheetSnapshot(
        excel_path=file_path,
        sheet_name=sheet_name,
        dimensions={"rows": 0, "cols": 0},
        data=[],
        merged_cells=[]
    )
```

#### 输出
- `SheetSnapshot` 对象：包含 Excel 数据

---

### 阶段 3: 代码生成 (Planning)

**目标**：使用获取到的 Excel 数据，调用 LLM 生成自动化代码

#### 输入
- `sheet_snapshot`: SheetSnapshot 对象
- `user_instruction`: 用户指令
- `language`: 脚本语言（PowerShell, Python, VBA）
- `max_context_tokens`: 最大上下文 token

#### 处理逻辑
```python
async def _handle_code_generation_phase(
    self,
    active_node_id: str,
    sheet_snapshot: SheetSnapshot,
    user_instruction: str,
    language: str,
    table_range: Optional[str],
    max_context_tokens: int,
    planner_model: str,
    planner_api_keys: Dict
) -> PlanningResult:
    """
    阶段 3: 代码生成

    使用获取到的 Excel 数据生成自动化代码

    返回: PlanningResult 对象
    """
    cua_id = f"excel_code_gen_{active_node_id}"

    # 1. 开始代码生成
    yield {
        "type": "cua_start",
        "cuaId": cua_id,
        "step": 3,
        "title": "生成 Excel 自动化代码",
        "screenshotIndex": 0
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": f"基于用户指令'{user_instruction}'和 Excel 数据生成 {language} 脚本",
        "kind": "planner"
    }

    # 2. 创建 planning 请求
    planning_request = PlanningRequest(
        sheet_snapshot=sheet_snapshot,
        user_instruction=user_instruction,
        language=language,
        llm_model=planner_model,
        table_range=table_range,
        max_context_tokens=max_context_tokens
    )

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": "调用 LLM 生成脚本...",
        "kind": "planner"
    }

    # 3. 异步执行 planning
    loop = asyncio.get_event_loop()
    planning_result = await loop.run_in_executor(
        None,
        lambda: plan_excel_sheet(planning_request, api_keys=planner_api_keys)
    )

    # 4. 处理结果
    if not planning_result.success:
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"脚本生成失败: {planning_result.error}",
            "kind": "planner"
        }

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "failed",
            "title": "代码生成失败"
        }

        raise Exception(f"Planning failed: {planning_result.error}")

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": f"脚本生成成功，共 {len((planning_result.generated_code or '').split(chr(10)))} 行代码",
        "kind": "planner"
    }

    if planning_result.warnings:
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"生成了 {len(planning_result.warnings)} 个警告: {', '.join(planning_result.warnings[:3])}",
            "kind": "planner"
        }

    # 5. 发送 cua_update（包含生成的代码）
    yield {
        "type": "cua_update",
        "cuaId": cua_id,
        "content": {
            "type": "code",
            "metadata": {
                "tool_name": "excel",
                "config": {
                    "language": language.lower(),
                    "execution_mode": "local",
                    "sheet_name": sheet_snapshot.sheet_name,
                    "table_range": table_range
                },
                "execution": {
                    "code": planning_result.generated_code or "",
                    "timeout": 120,
                    "retry_count": 0,
                    "validation_rules": ["check_file_exists", "validate_output"]
                },
                "result": {
                    "status": "pending",
                    "output": "",
                    "generated_files": [],
                    "execution_time": 0,
                    "side_effects": []
                }
            }
        },
        "kind": "actor"
    }

    yield {
        "type": "cua_end",
        "cuaId": cua_id,
        "status": "completed",
        "title": "代码生成完成"
    }

    return planning_result
```

#### 输出
- `PlanningResult` 对象：包含生成的代码

---

### 阶段 4: 代码执行 (Execution)

**目标**：将生成的代码发送给前端执行

#### 输入
- `planning_result`: PlanningResult 对象
- `sheet_snapshot`: SheetSnapshot 对象

#### 处理逻辑
```python
async def _handle_code_execution_phase(
    self,
    active_node_id: str,
    planning_result: PlanningResult,
    sheet_snapshot: SheetSnapshot
) -> None:
    """
    阶段 4: 代码执行

    将代码发送给前端执行
    """
    cua_id = f"excel_execution_{active_node_id}"

    # 1. 开始执行阶段
    yield {
        "type": "cua_start",
        "cuaId": cua_id,
        "step": 4,
        "title": "发送代码到前端执行",
        "screenshotIndex": 0
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": "准备发送代码到前端执行器",
        "kind": "planner"
    }

    # 2. 发送 tool_call 请求前端执行
    yield {
        "type": "tool_call",
        "content": {
            "action": {
                "type": "excel_execute_code",
                "payload": {
                    "generated_code": planning_result.generated_code,
                    "language": planning_result.language,
                    "excel_path": sheet_snapshot.excel_path,
                    "sheet_name": sheet_snapshot.sheet_name,
                    "operation_intent": planning_result.operation_intent
                }
            }
        }
    }

    yield {
        "type": "cua_delta",
        "cuaId": cua_id,
        "reasoning": "已发送代码到前端，等待执行结果",
        "kind": "planner"
    }

    yield {
        "type": "cua_end",
        "cuaId": cua_id,
        "status": "completed",
        "title": "代码已发送到前端"
    }

    # 3. 节点暂时完成（等待执行结果）
    yield {
        "type": "node_complete",
        "content": {
            "vlm_plan": {
                "is_node_completed": False,  # 等待执行结果
                "Observation": f"已生成并发送 {planning_result.language} 脚本到前端",
                "Reasoning": f"分析了 Excel 数据（{sheet_snapshot.dimensions.get('rows', 0)} 行 x {sheet_snapshot.dimensions.get('cols', 0)} 列），生成了自动化脚本",
                "Action": "等待前端执行器完成代码执行",
                "node_completion_summary": "等待执行结果",
                "token_usage": planning_result.token_usage,
                "excel_planning": {
                    "operation_intent": planning_result.operation_intent,
                    "generated_code": planning_result.generated_code,
                    "language": planning_result.language,
                    "warnings": planning_result.warnings,
                    "sheet_dimensions": sheet_snapshot.dimensions
                }
            }
        }
    }
```

---

## 📝 完整流程示例

### 用户输入
```json
{
    "user_instruction": "帮我统计 C:\\Reports\\销售数据.xlsx 中 Sheet1 的总销售额",
    "language": "PowerShell",
    "max_context_tokens": 8000
}
```

### 完整执行流程

```
[阶段 1: 参数规划]
  cua_start (step=1, title="Excel 参数规划")
  cua_delta "分析用户指令：帮我统计..."
  cua_delta "从指令中提取到文件路径：C:\\Reports\\销售数据.xlsx"
  cua_delta "参数规划完成 - 文件: ..., 工作表: Sheet1"
  cua_end (status="completed")

  ↓ 参数: file_path="C:\\Reports\\销售数据.xlsx", sheet_name="Sheet1"

[阶段 2: 数据请求]
  cua_start (step=2, title="请求 Excel 数据")
  cua_delta "准备请求 Excel 快照数据..."

  cua_request ← 关键！使用 cua_request 机制
    requestId: "req_excel_a1b2c3d4"
    requestType: "excel_snapshot"
    params: {
      file_path: "C:\\Reports\\销售数据.xlsx",
      sheet_name: "Sheet1",
      include_formulas: true,
      max_rows: 800
    }

  cua_delta "已发送数据请求，等待前端返回..."

  [等待 Backend → Local Engine → 数据返回]

  cua_delta "收到 Excel 数据，工作簿: 销售数据.xlsx"
  cua_delta "数据转换完成，行数: 100, 列数: 5"
  cua_end (status="completed")

  ↓ 数据: SheetSnapshot(100行 x 5列)

[阶段 3: 代码生成]
  cua_start (step=3, title="生成 Excel 自动化代码")
  cua_delta "基于用户指令和 Excel 数据生成 PowerShell 脚本"
  cua_delta "调用 LLM 生成脚本..."
  cua_delta "脚本生成成功，共 15 行代码"

  cua_update
    content: {
      type: "code",
      metadata: {
        execution: {
          code: "... PowerShell 代码 ..."
        }
      }
    }

  cua_end (status="completed")

  ↓ 代码: PowerShell 脚本

[阶段 4: 代码执行]
  cua_start (step=4, title="发送代码到前端执行")
  cua_delta "准备发送代码到前端执行器"

  tool_call ← 请求前端执行
    action: {
      type: "excel_execute_code",
      payload: {
        generated_code: "...",
        language: "PowerShell"
      }
    }

  cua_delta "已发送代码到前端，等待执行结果"
  cua_end (status="completed")

  node_complete
    is_node_completed: false  # 等待执行结果

[等待前端执行...]

[阶段 5: 处理执行结果]
  (当 current_node_state 包含 execution_result 时)

  cua_start (step=5, title="Excel 脚本执行结果")
  cua_delta "Excel 脚本执行成功，耗时 2.5 秒"
  cua_delta "生成了 1 个文件: 销售汇总.xlsx"

  cua_update
    content: {
      metadata: {
        result: {
          status: "success",
          output: "总销售额: ¥1,234,567",
          generated_files: ["销售汇总.xlsx"]
        }
      }
    }

  cua_end (status="completed")

  node_complete
    is_node_completed: true  # 最终完成
```

---

## 🔑 关键改进点

### 1. **参数规划阶段**
- ✅ 分析用户指令，智能提取文件路径、工作表名称
- ✅ 支持从配置或指令中获取参数
- ✅ 灵活的参数提取策略

### 2. **使用 cua_request 机制**
- ✅ 动态请求 Excel 数据
- ✅ 复用已实现的 request_manager
- ✅ 支持超时和错误处理
- ✅ 与 Backend 和 Local Engine 完整集成

### 3. **数据转换**
- ✅ 将 Local Engine 返回的数据转换为 SheetSnapshot
- ✅ 支持值、公式、图表等数据
- ✅ 处理多个工作表

### 4. **清晰的阶段划分**
- ✅ 4 个独立阶段，每个阶段有明确的输入输出
- ✅ 每个阶段都有对应的 CUA 事件
- ✅ 便于调试和维护

---

## 📦 需要修改的文件

### 1. handler.py（主要修改）
- 添加 `_handle_parameter_planning_phase()`
- 添加 `_handle_data_request_phase()`
- 修改 `_handle_planning_phase()` 为 `_handle_code_generation_phase()`
- 修改 `_handle_execution_phase()` 为 `_handle_code_execution_phase()`
- 添加辅助方法：
  - `_convert_excel_data_to_snapshot()`
  - `_col_to_letter()`
  - `_calculate_max_rows()`
  - `_create_default_snapshot()`
- 修改主入口 `excel_cua_node_inference_streaming()`

### 2. 导入依赖
```python
# 新增导入
from useit_ai_run.request_manager import request_manager
import uuid
import asyncio
import re
```

---

## ⚠️ 注意事项

### 1. Local Engine 必须实现
- `get_excel_snapshot` 动作处理器
- 支持参数：
  - `file_path`
  - `sheet_name`
  - `snapshot_type`
  - `include_formulas`
  - `include_charts`
  - `max_rows`

### 2. 错误处理
- 超时处理：如果 cua_request 超时，使用默认 snapshot
- 数据验证：验证 Local Engine 返回的数据格式
- 降级策略：如果无法获取数据，仍然尝试生成通用代码

### 3. 性能考虑
- 限制最大行数（根据 max_context_tokens）
- 可选择只获取部分数据（snapshot_type）
- 缓存机制（如果同一个文件多次请求）

---

## ✅ 实施清单

### 阶段 1: 核心功能
- [ ] 实现参数规划阶段
- [ ] 实现数据请求阶段（使用 cua_request）
- [ ] 实现数据转换方法
- [ ] 修改代码生成阶段
- [ ] 修改代码执行阶段

### 阶段 2: 测试
- [ ] 单元测试：参数提取
- [ ] 单元测试：数据转换
- [ ] 集成测试：完整流程
- [ ] 错误场景测试

### 阶段 3: 优化
- [ ] 性能优化（数据大小限制）
- [ ] 缓存机制
- [ ] 更智能的参数提取（使用 LLM）

---

## 🎯 下一步

请检查这个设计方案，确认：
1. ✅ 流程是否符合预期？
2. ✅ 参数规划的策略是否合理？
3. ✅ cua_request 的使用是否正确？
4. ✅ 数据格式转换是否完整？
5. ✅ 是否有其他需要考虑的点？

确认后，我将开始实施代码修改。
