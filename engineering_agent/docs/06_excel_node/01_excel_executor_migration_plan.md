# Excel Node（由 excel_executor 迁移）前后端拆分方案

## 背景与目标

当前 `engineering_agent/local_engine/controllers/excel/excel_executor` 将以下能力**耦合在同一条链路**中：

- **获取 Excel 内容**：`text_based/excel_reader.py`（openpyxl 读 `.xlsx`）
- **上下文管理**：`text_based/context_manager.py`（压缩/分片/估算 token）
- **AI planning（LLM）**：
  - `text_based/instruction_parser.py`（LLM：用户指令 → 结构化操作意图）
  - `text_based/com_code_generator.py`（LLM：操作意图 → 可执行 COM 脚本）
- **实施运行**：
  - `core/executor.py`（执行 PowerShell / Python 脚本）
  - `excel_window_manager.py`（打开/激活 Excel 窗口）
- **接口层**：`api.py`（FastAPI + streaming，把以上全部串起来）

你的迁移需求是：

- **所有涉及 AI 的 planning 全部放在后端**
- **实施运行代码、获取 Excel 内容全部放在前端**
- 前后端实现为 **两个独立模块**（不需要做成 Flask/FastAPI；也不需要处理二者如何调用）

本方案的目标是：在不大改现有 `excel_executor` 的前提下，抽出两个“独立可用”的参考实现包，并定义清晰的数据契约，方便你后续接线。

---

## 新架构：前端 / 后端责任边界

### 前端（Excel Runtime）

前端负责“**拿到表格内容 & 执行**”，不做任何 LLM 推理：

- **读取 Excel 内容**：从本地 Excel 文件读出 `SheetSnapshot`
- **运行脚本**：执行后端产出的 PowerShell/Python 脚本（或你未来的其它执行形态）
- **窗口/应用层交互**：打开/激活 Excel、聚焦窗口等
- **可选**：执行前做脚本 review/确认；执行后做结果校验（非 AI）

对应现有模块映射：

- `ExcelTextReader`（`text_based/excel_reader.py`）→ 前端
- `CodeExecutor`（`core/executor.py`）→ 前端
- `open_or_activate_excel`（`excel_window_manager.py`）→ 前端

### 后端（AI Planner）

后端只负责“**planning**”，即：把 `SheetSnapshot + UserInstruction` 转换为可执行产物与结构化计划：

- **上下文处理**：压缩、分片策略、token 估算（非 AI，但属于 planning 管线的一部分）
- **指令理解**（LLM）：用户指令 + sheet context → `operation_intent`
- **代码生成**（LLM）：`operation_intent` → `generated_code`
- **安全约束（planning 侧）**：生成结果的基础校验（例如：代码块提取、危险关键字提示等）
- **不做执行、不读本地 Excel 文件**

对应现有模块映射：

- `ContextManager`（`text_based/context_manager.py`）→ 后端
- `InstructionParser`（`text_based/instruction_parser.py`）→ 后端（LLM）
- `COMCodeGenerator`（`text_based/com_code_generator.py`）→ 后端（LLM）
- `core/llm/*`（LLM 调用）→ 后端

---

## 数据契约（前端 → 后端）

后端不读文件，因此前端需要把 sheet 内容以 JSON 形式发送给后端。

### SheetSnapshot（核心输入）

- `excel_path`: `string`（用于后端生成脚本时写入目标文件路径；也可后续改成占位符）
- `sheet_name`: `string`
- `dimensions`: `{ "rows": int, "cols": int }`
- `merged_cells`: `string[]`（例如 `"A1:B1"`）
- `data`: `CellData[]`

`CellData` 字段建议保持与现有 `ExcelTextReader` 对齐：

- `row`: `int`
- `col`: `string`（列字母，如 `"A"`）
- `col_idx`: `int`（列索引，从 1 开始）
- `value`: `any`
- `formula`: `string | null`
- `data_type`: `string`
- `is_merged`: `bool`

> 备注：如果你未来需要后端做更强的 planning（例如识别表头/表格区域/数据类型推断），可以在 `SheetSnapshot` 中补充 `row_heights / col_widths` 或其它结构化信息；但本次迁移保持最小改动。

### PlanningRequest（前端 → 后端）

- `sheet_snapshot`: `SheetSnapshot`
- `user_instruction`: `string`
- `language`: `"PowerShell" | "Python"`
- `llm_model`: `string`（如 `"gpt-5.1"`）
- `table_range`: `string | null`（可选；保持与现有逻辑一致）
- `max_context_tokens`: `int`（可选，默认 8000）

---

## 数据契约（后端 → 前端）

### PlanningResult（后端 → 前端）

建议输出结构如下（兼容你后续做 streaming / 审批 / 回滚扩展）：

- `success`: `bool`
- `language`: `"PowerShell" | "Python"`
- `operation_intent`: `object | null`（结构与现有 `InstructionParser` 输出一致）
- `generated_code`: `string | null`
- `warnings`: `string[]`（例如：检测到潜在危险命令、路径不匹配、未显式包含 excel_path 等）
- `token_usage`: `object`（如 `{ "gpt-5.1": 1234 }`）
- `error`: `string | null`

---

## 端到端流程（概念）

### 1) 前端：读取 Excel → 构造 SheetSnapshot

- 输入：`excel_path`, `sheet_name`, 可选 `table_range / max_rows / max_cols`
- 输出：`SheetSnapshot`（JSON，可直接传给后端）

### 2) 后端：AI planning（不读文件、不执行）

- 输入：`PlanningRequest`
- 过程：
  - 压缩 sheet 内容（必要时分片，仅做 planning）
  - LLM：指令解析 → `operation_intent`
  - LLM：代码生成 → `generated_code`
  - 基础安全提示/校验 → `warnings`
- 输出：`PlanningResult`

### 3) 前端：执行 generated_code（可选）

- 输入：`generated_code`, `language`, `excel_path`
- 过程：
  - （可选）打开/激活 Excel 窗口
  - 执行脚本
  - 收集 stdout/stderr
- 输出：`ExecutionResult`

---

## 参考落地目录（本次迁移在 repo 内新增）

> 说明：以下两个包是“独立可用”的参考实现骨架，不依赖 Web 框架；你后续接线时可以按自己的调用方式封装。

### 后端包：`excel_node_backend`（AI Planner）

路径：`engineering_agent/local_engine/controllers/excel/excel_node_backend/`

- `planner.py`
  - 纯 planning：输入 `PlanningRequest`（包含 sheet_snapshot），输出 `PlanningResult`
  - 依赖 LLM：复用 `excel_executor/text_based/instruction_parser.py` 与 `com_code_generator.py`
  - **不依赖 openpyxl / 不读取 excel 文件 / 不执行脚本**
- `context.py`
  - 轻量上下文压缩与 token 估算（避免引入 openpyxl，仅处理 snapshot）

### 前端包：`excel_node_frontend`（Excel Runtime）

路径：`engineering_agent/local_engine/controllers/excel/excel_node_frontend/`

- `snapshot.py`
  - 读取 `.xlsx` → 产出 `SheetSnapshot`
  - 复用 `excel_executor/text_based/excel_reader.py`（openpyxl）
- `runtime.py`
  - 打开/激活 Excel + 执行后端返回脚本
  - 复用 `excel_executor/excel_window_manager.py` 与 `excel_executor/core/executor.py`

---

## 现有代码到新边界的映射（总结）

| 现有文件/类 | 归属 | 迁移后建议 |
|---|---|---|
| `text_based/excel_reader.py` (`ExcelTextReader`) | 前端 | 前端读取内容 → `SheetSnapshot` |
| `text_based/context_manager.py` (`ContextManager`) | 后端 | 后端做 planning 上下文处理（本次用轻量 `context.py` 替代，避免 openpyxl 依赖） |
| `text_based/instruction_parser.py` | 后端 | 后端 LLM：指令 → `operation_intent` |
| `text_based/com_code_generator.py` | 后端 | 后端 LLM：`operation_intent` → `generated_code` |
| `core/executor.py` (`CodeExecutor`) | 前端 | 前端执行脚本 |
| `excel_window_manager.py` | 前端 | 前端打开/激活 Excel |
| `api.py`（FastAPI streaming） | 不需要 | 迁移后不使用（你后续自行接线） |

---

## 关键约束与注意事项

- **后端不应依赖本地 Excel 文件**：只能基于前端上传的 `SheetSnapshot` 做推理。
- **脚本中的路径问题**：当前 `COMCodeGenerator` 会把 `excel_path` 写进脚本；如果你未来希望后端完全不知道路径，可改为生成占位符（例如 `${EXCEL_PATH}`），由前端执行前替换。
- **大表分片**：现有 `SheetProcessor` 对多分片只处理第一个 chunk；本迁移方案保持一致（可作为后续 Phase 2 改进）。
- **安全**：现有 `CodeExecutor` 做了黑名单校验；建议前端执行前保留人工确认（尤其是 `execute_immediately` 场景）。

---

## 后续可选增强（不在本次最小迁移范围内）

- **更强的结构化输出**：后端返回“操作步骤列表（AST/IR）”，前端用确定性执行器落到 COM，而不是返回脚本字符串。
- **执行后验证闭环**：前端执行后重新读表，对比变更 diff，再决定是否二次 planning。
- **跨平台执行**：当前 `CodeExecutor` 默认调用 `powershell.exe`，在 Linux 环境需要替换执行策略（例如容器内 pwsh 或改为 Python COM/Graph 等）。


