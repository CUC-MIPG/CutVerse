# Prompt 管理指南

本文档介绍 AI Agent 系统的运行逻辑、各环节使用的 Prompt，以及如何修改它们。

---

## 一、系统整体架构

```
用户输入
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│                    Workflow Executor                         │
│  (根据 JSON 配置依次执行各个 Agent/Node)                      │
└─────────────────────────────────────────────────────────────┘
    │
    ├──▶ [Agent] CUAAgent ──────▶ 控制计算机执行操作（截图、点击、输入）
    │
    ├──▶ [Agent] GeneralAgent ──▶ 通用任务处理（AutoCAD设计、Excel计算）
    │
    ├──▶ [Node] RAGNode ────────▶ 检索增强生成（查询扩展→检索→报告生成）
    │
    └──▶ [Node] ExportNode ─────▶ 导出 Word 文档
```

---

## 二、各环节 Prompt 说明

### 2.1 工作流规划 (Workflow Planner)

当用户需要 AI 自动优化或生成工作流配置时使用。

| Prompt 名称 | 用途 | 文件位置 |
|------------|------|---------|
| `WORKFLOW_PLAN_SYSTEM_PROMPT` | 指导 AI 如何优化工作流 JSON 配置 | `prompts/workflow/planner.py` |
| `WORKFLOW_SUGGEST_PROMPT` | 让 AI 分析工作流并提出改进建议 | `prompts/workflow/planner.py` |

**调用时机**：
- 用户请求优化现有工作流
- 用户描述需求，让 AI 自动生成工作流

---

### 2.2 CUA Agent (Computer Use Agent)

控制计算机执行操作，如截图、点击按钮、输入文字等。

| Prompt 名称 | 用途 | 文件位置 |
|------------|------|---------|
| `CUA_DEFAULT_SYSTEM_PROMPT` | CUA Agent 的默认系统提示词 | `prompts/agent/cua.py` |

**调用时机**：
- 工作流中执行 CUAAgent 步骤
- 需要自动操作软件界面时

**工作流程**：
```
截图 → AI分析屏幕 → 生成操作指令 → 执行操作 → 再截图... → 任务完成
```

**注意**：CUA 的具体任务指令通常在工作流的 `input.template` 中定义，而非在 `CUA_DEFAULT_SYSTEM_PROMPT` 中。

---

### 2.3 General Agent

通用任务处理 Agent，用于 AutoCAD 设计、Excel 计算等。

| Prompt 名称 | 用途 | 文件位置 |
|------------|------|---------|
| `GENERAL_AGENT_SYSTEM_PROMPT` | 定义 Agent 角色和可用工具 | `prompts/agent/general.py` |

**调用时机**：
- 用户请求修改设计参数
- 用户请求进行工程计算
- 用户请求绘制 AutoCAD 图纸

**可用工具**：
1. `modify_design` - 修改设计参数
2. `replicate_drawing` - 输出到 AutoCAD
3. `preliminary_calculation` - Excel 工程计算

---

### 2.4 RAG Node (检索增强生成)

基于 RAG 的智能查询和报告生成，分三个阶段：

| 阶段 | Prompt 名称 | 用途 | 文件位置 |
|-----|------------|------|---------|
| ① 查询扩展 | `QUERY_EXPANSION_SYSTEM_PROMPT` | 将用户问题扩展为多个具体查询 | `prompts/node/rag.py` |
| ② 检索 | (无 Prompt) | 调用 Pathway API 检索文档 | - |
| ③ 报告生成 | `REPORT_GENERATION_SYSTEM_PROMPT` | 根据检索结果生成结构化报告 | `prompts/node/rag.py` |

**调用时机**：
- 工作流中执行 RAGNode 步骤
- 需要检索历史数据并生成报告时

**工作流程**：
```
用户问题 → 查询扩展(生成2-3个查询) → 并行检索 → AI生成报告
```

---

### 2.5 工作流模板 (Workflow Templates)

预定义的工作流使用的任务指令模板。

| Prompt 名称 | 用途 | 文件位置 |
|------------|------|---------|
| `CUA_CHANNEL_COMPARISON_PROMPT` | 渠道比选工作流的 CUA 任务指令 | `prompts/workflow/templates.py` |
| `RAG_CHANNEL_COMPARISON_PROMPT` | 渠道比选工作流的报告生成模板 | `prompts/workflow/templates.py` |

**注意**：这些是特定业务场景的模板，实际使用时会作为工作流步骤的 `input.template`。

---

## 三、Prompt 文件结构

```
backend/app/prompts/
├── __init__.py                 # 统一导出
├── README.md                   # 本文档
│
├── workflow/                   # 工作流相关
│   ├── __init__.py
│   ├── planner.py             # 工作流规划 Prompt
│   │   ├── WORKFLOW_PLAN_SYSTEM_PROMPT
│   │   └── WORKFLOW_SUGGEST_PROMPT
│   └── templates.py           # 业务工作流模板
│       ├── CUA_CHANNEL_COMPARISON_PROMPT
│       └── RAG_CHANNEL_COMPARISON_PROMPT
│
├── agent/                      # Agent 相关
│   ├── __init__.py
│   ├── cua.py                 # CUA Agent Prompt
│   │   └── CUA_DEFAULT_SYSTEM_PROMPT
│   └── general.py             # General Agent Prompt
│       └── GENERAL_AGENT_SYSTEM_PROMPT
│
└── node/                       # Node 相关
    ├── __init__.py
    └── rag.py                 # RAG Node Prompt
        ├── QUERY_EXPANSION_SYSTEM_PROMPT
        └── REPORT_GENERATION_SYSTEM_PROMPT
```

---

## 四、如何修改 Prompt

### 4.1 找到对应文件

根据你要修改的功能，找到对应的 Prompt 文件：

| 要修改的功能 | 文件路径 |
|-------------|---------|
| CUA 默认行为 | `backend/app/prompts/agent/cua.py` |
| General Agent 行为 | `backend/app/prompts/agent/general.py` |
| RAG 查询扩展逻辑 | `backend/app/prompts/node/rag.py` |
| RAG 报告生成格式 | `backend/app/prompts/node/rag.py` |
| 工作流规划逻辑 | `backend/app/prompts/workflow/planner.py` |
| 渠道比选模板 | `backend/app/prompts/workflow/templates.py` |

### 4.2 修改示例

**示例 1：修改 RAG 报告的输出格式**

编辑 `backend/app/prompts/node/rag.py`：

```python
REPORT_GENERATION_SYSTEM_PROMPT = """你是一个专业的分析报告生成助手...

# 在这里修改报告的结构要求
# 比如添加新的章节、修改格式等
"""
```

**示例 2：修改 CUA 的默认行为**

编辑 `backend/app/prompts/agent/cua.py`：

```python
CUA_DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful assistant..."
    # 在这里修改 CUA 的默认行为说明
)
```

**示例 3：添加新的工作流模板**

编辑 `backend/app/prompts/workflow/templates.py`：

```python
# 添加新的模板
NEW_WORKFLOW_PROMPT = """请按照以下步骤执行...
{user_input}
"""
```

然后在 `__init__.py` 中导出：

```python
from app.prompts.workflow.templates import NEW_WORKFLOW_PROMPT
```

### 4.3 修改后生效

修改 Prompt 文件后，**无需重启服务**即可生效（下次调用时会使用新的 Prompt）。

---

## 五、常见修改场景

### 场景 1：让 AI 生成更详细的报告

修改 `prompts/node/rag.py` 中的 `REPORT_GENERATION_SYSTEM_PROMPT`，添加更多结构要求。

### 场景 2：修改 CUA 操作软件的方式

1. 如果是通用行为 → 修改 `prompts/agent/cua.py`
2. 如果是特定任务 → 修改工作流 JSON 的 `input.template`

### 场景 3：调整查询扩展的数量

修改 `prompts/node/rag.py` 中的 `QUERY_EXPANSION_SYSTEM_PROMPT`：
```python
# 修改这一行
5. 生成的查询数量在 1-3 个之间
```

### 场景 4：添加新的业务工作流

1. 在 `prompts/workflow/templates.py` 中添加新的 Prompt 模板
2. 在 `workflow/examples/` 中创建对应的 JSON 配置文件

---

## 六、Prompt 编写建议

1. **明确角色定位**：开头说明 AI 的角色和目标
2. **结构化要求**：用 Markdown 格式组织输出要求
3. **提供示例**：对于复杂格式，给出具体示例
4. **设置边界**：明确说明什么可以做，什么不可以做
5. **使用变量**：用 `{variable}` 占位符支持动态内容

---

## 七、快速参考

| 我想... | 修改这个文件 |
|--------|------------|
| 改变 AI 生成报告的格式 | `prompts/node/rag.py` |
| 改变 CUA 操作电脑的方式 | `prompts/agent/cua.py` |
| 改变工程设计 Agent 的行为 | `prompts/agent/general.py` |
| 改变工作流优化的逻辑 | `prompts/workflow/planner.py` |
| 添加新的业务流程模板 | `prompts/workflow/templates.py` |

