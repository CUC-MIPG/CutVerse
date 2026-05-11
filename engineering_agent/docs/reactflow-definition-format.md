# React Flow 存储的 `definition` 格式说明（节点 Key/Value 详解）

本文档描述本项目在数据库（Supabase `workflows.definition`，JSONB）中存储的 React Flow 图（Graph）结构，重点说明 **各类 node 的 key/value（尤其是 `node.data`）**。

数据结构的 TypeScript 来源：`frontend/src/features/workflow/types.ts`、`frontend/src/features/workflow/components/WorkflowEditor/utils/nodeFactory.ts`。

---

## 1. 顶层结构：`Graph`（也就是 `definition`）

`definition` 是一个 Graph 对象：

```ts
interface Graph {
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
  viewport: Viewport; // 画布视口（平移/缩放）
}
```

- **nodes**：节点数组（React Flow 的 Node）
- **edges**：连线数组（React Flow 的 Edge）
- **viewport**：视口 `{ x, y, zoom }`（对应 React Flow 的 viewport）

---

## 2. `nodes[]`：节点对象字段说明（`WorkflowNode`）

### 2.1 Node 顶层字段（React Flow 侧）

> 注意：在本项目里，React Flow 的 `node.type` **固定为 `"custom"`**，真正的业务类型在 `node.data.type`。

| Key | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `id` | `string` | ✅ | 节点唯一 ID。通常是时间戳拼接随机数（见 `generateNodeId()`），也可能是 `crypto.randomUUID()` 生成的 UUID（例如从演示解析生成图时）。 |
| `type` | `"custom"` | ✅ | React Flow 节点渲染类型，本项目固定使用自定义节点组件。 |
| `data` | `NodeData` | ✅ | **业务数据**（见下文 2.2/3）。关键：`data.type` 才是节点业务类型。 |
| `position` | `{x:number,y:number}` | ✅ | 节点在画布的坐标。对普通节点是绝对坐标；对 `extent:'parent'` 的子节点是相对父节点坐标。 |
| `positionAbsolute` | `{x:number,y:number}` | ⚠️建议 | React Flow 计算的绝对坐标。本项目会写入并保存；若缺失，前端会做容错补齐（避免 React Flow 崩溃）。 |
| `targetPosition` | `'left' \| 'right' \| 'top' \| 'bottom'` | 可选 | 仅用于提示 Handle 的方向（UI 表现）；实际 Handle 由自定义 Node 组件决定。 |
| `sourcePosition` | `'left' \| 'right' \| 'top' \| 'bottom'` | 可选 | 同上。 |
| `width` | `number` | 可选 | 节点宽度。loop 节点常见为 800；其他节点常见为 240。 |
| `height` | `number` | 可选 | 节点高度。 |
| `style` | `object` | 可选 | React Flow 样式透传。本项目用它来给 loop 节点设置 `zIndex:-1`、以及保存宽高等。 |
| `selected` | `boolean` | ✅ | React Flow 的选中状态。通常保存为 `false`，但本项目允许持久化。 |
| `parentNode` | `string` | 可选 | 仅在节点属于某个 Loop 容器时存在，值为父 Loop 节点的 `id`。 |
| `extent` | `'parent'` \| 其他 | 可选 | 当为 `'parent'` 时，表示该节点坐标相对 `parentNode`，并被限制在父节点范围内。Loop 内置的 `loop-start`/`loop-end` 使用该机制。 |

### 2.2 Node 的业务数据：`node.data`（通用字段）

所有节点的 `data` 都继承如下通用字段：

| Key | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `type` | `NodeType` | ✅ | **节点业务类型**（不是 React Flow 的 `node.type`）。 |
| `title` | `string` | ✅ | 节点标题（UI Header）。默认值来自 `NODE_CONFIGS[type].defaultTitle`。 |
| `desc` | `string` | 可选 | 描述/备注（部分节点会在 UI 的 body 中展示）。 |
| `selected` | `boolean` | ✅ | 业务侧选中状态（与 node 顶层 `selected` 并存）。本项目在复制/粘贴时会置为 `false`。 |
| `trace_info` | `TraceInfo` | 可选 | 关联演示/执行追踪信息（视频、封面、task 描述等）。 |

> **兼容性说明**：历史数据/外部生成的数据可能包含额外字段（例如 GUI Milestone 里可能出现 `model_mode`、`multiple_inputs` 等）。前端通常会“透传保存”，因此落库 JSON 可能 **超出** `types.ts` 的严格定义，但核心字段仍以本文为准。

---

## 3. 各节点类型 `node.data` 专有字段（按 `NodeType`）

本项目 `NodeType` 取值（见 `types.ts`）：

`start`、`end`、`tool-use`、`computer-use`、`browser-use`、`human-in-the-loop`、`if-else`、`loop`、`loop-start`、`loop-end`、`mcp-use`

下面只列 **在 `data` 中额外出现的字段**（不再重复 2.2 的通用字段）。

### 3.1 `start`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `variables` | `Variable[]` | `[]` | 输入变量定义（工作流输入）。 |

`Variable`：

| Key | 类型 | 说明 |
|---|---|---|
| `name` | `string` | 变量名 |
| `type` | `'string' \| 'number' \| 'boolean' \| 'object'` | 变量类型 |
| `default` | `any` | 默认值（可选） |
| `required` | `boolean` | 是否必填（可选） |

### 3.2 `end`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `outputs` | `any[]` | `[]` | 输出定义（当前为占位/透传）。 |

### 3.3 `tool-use`（Tool Use）

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `prompt` | `string` | `''` | LLM 指令/提示词。 |
| `model` | `string` | 可选 | 模型名（如果需要固定）。 |
| `tools` | `string[]` | 可选 | 工具列表（UI 会渲染只读 chips，例如 `web_search` / `file_search` / `mcp`）。 |
| `toolSettings` | `Record<string, any>` | 可选 | 按工具粒度的配置（例如 `{ web_search: { ... } }`）。 |
| `outputFormat` | `'text' \| 'json' \| 'markdown'` | 可选 | 输出格式偏好。 |

### 3.4 `computer-use`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `instruction` | `string` | `''` | 操作指令（UI body 里会展示）。 |
| `task_tips` | `string` | `''` | 提示/注意事项。 |
| `model` | `string` | `'openai-computer-use-preview'` | 默认模型标识。 |
| `action_type` | `'gui' \| 'autocad' \| 'excel' \| 'word'` | `'gui'` | 操作类型，用于分发到不同的处理器。 |
| `steps` | `Step[]` | 可选 | 从录屏/解析生成的步骤记录。 |
| `detailed_steps` | `DetailedStep[]` | 可选 | 详细步骤（结构同 GUI Milestone）。 |

`Step`：

| Key | 类型 | 说明 |
|---|---|---|
| `timestamp` | `string` | 时间戳（如 `"01:02"`） |
| `action` | `string` | 动作描述 |

### 3.5 `browser-use`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `query` | `string` | `''` | 搜索 query（轻量占位）。 |

### 3.6 `human-in-the-loop`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `human_task_query` | `string` | `''` | 需要人工确认/执行的任务描述。 |

### 3.7 `if-else`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `conditions` | `{label:string,expression:string}[]` | `[{label:'if',expression:''}]` | 条件列表。Else 为隐式分支。 |

**If/Else 的 edge handle 规则（很重要）**

- 本项目的 If/Else 节点在右侧会渲染多个 source handle，并且 **显式设置了 handle `id`**：
  - 第一个条件：`id: "if"`
  - 后续条件：`id: "elseif-1"`, `elseif-2` ...
  - Else 分支：`id: "else"`
- 因此与 If/Else 相连的 edge 通常会在 `sourceHandle` 存储上述字符串之一，用于区分走哪条分支。

### 3.8 `loop`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `max_iterations` | `number` | `10` | 最大迭代次数（当前为轻量占位）。 |

**Loop 的“容器节点”规则（很重要）**

- `loop` 节点本身是一个容器（可 resize），通常会带：
  - `style.zIndex = -1`（让容器在最底层）
  - `width/height`（并可能也写在 `style.width/style.height`）
- 被包含在 loop 内的节点，会带：
  - `parentNode: <loopId>`
  - `position` 变为相对坐标（相对 loop 左上角）
  - `positionAbsolute` 仍保存绝对坐标
- 进入/离开 loop 时，前端会做边的清理：如果一条边跨越 loop 内外，可能会被过滤掉以保持一致性。

### 3.9 `loop-start` / `loop-end`

这两个节点通常由“创建 loop”动作自动生成，作为 loop 内部的起止点，且 **必须** 作为 loop 的子节点存在：

- Node 顶层字段一般包含：
  - `parentNode: <loopId>`
  - `extent: "parent"`
  - `position`（相对坐标，例如 `{x:50,y:150}`）
  - `positionAbsolute`（绝对坐标）

业务字段没有额外配置项（除通用字段外）。

### 3.12 `mcp-use`

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `human_task_query` | `string` | `''` | 任务提示词/输入。 |
| `mcp_server_name` | `string` | `''` | MCP server 名称/标识（例如 `excel_executor`）。 |
| `mcp_function_info` | `string` | `''` | MCP 能力描述（用于 UI 展示/帮助用户选择）。 |

---

## 4. `edges[]`：连线对象字段说明（`WorkflowEdge`）

### 4.1 Edge 顶层字段

| Key | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `id` | `string` | ✅ | 连线 ID。常见格式为 `${source}-${sourceHandle}-${target}-${targetHandle}` 或简化 `${source}-${target}`。 |
| `type` | `"custom"` | ✅ | 本项目固定使用自定义 Edge 组件。 |
| `source` | `string` | ✅ | 源节点 ID。 |
| `target` | `string` | ✅ | 目标节点 ID。 |
| `sourceHandle` | `string \| null` | 可选 | 源 Handle 的 id。**大部分节点不设置 handle id**，因此可能为空/缺失；If/Else 例外（见 3.7）。 |
| `targetHandle` | `string \| null` | 可选 | 目标 Handle 的 id。多数情况下为空/缺失。 |
| `data` | `EdgeData` | 可选 | 业务侧连线数据（项目里既有“完整写入”的情况，也有只写 `isInLoop` 的情况）。 |
| `zIndex` | `number` | 可选 | 层级（通常为 0）。 |

### 4.2 Edge `data` 字段（项目约定）

| Key | 类型 | 默认 | 说明 |
|---|---|---|---|
| `isInLoop` | `boolean` | `false` | 是否位于 loop 内部。 |
| `isInIteration` | `boolean` | 可选 | 是否位于 loop 的一次迭代中（历史字段/扩展字段）。 |
| `sourceType` | `NodeType` | 可选 | 源节点业务类型（有些历史数据会写入）。 |
| `targetType` | `NodeType` | 可选 | 目标节点业务类型（有些历史数据会写入）。 |

---

## 5. 常见坑/约束（落库时建议遵守）

- **node 的业务类型一定写在 `node.data.type`**；`node.type` 必须是 `"custom"`，否则 UI 不会按预期渲染。
- **尽量保证 `position` 不为 null 且包含 `{x,y}`**。历史脏数据会导致 React Flow 运行时崩溃；前端虽有 `sanitizeNodes` 兜底，但不建议依赖。
- **Loop 子节点**：
  - 若有 `parentNode`，建议同时写 `positionAbsolute`（绝对坐标），并确保 `parentNode` 指向的节点确实存在。
  - 若 `extent:'parent'` 但 `parentNode` 缺失，会导致异常行为（前端会降级处理，但不建议出现）。
- **If/Else 的分支连线**：`sourceHandle` 建议使用 `if/elseif-N/else`，以便区分分支。

---

## 6. 示例（最小可用）

### 6.1 一个最小 Graph（Start -> End）

```json
{
  "edges": [
    {
      "id": "1766486499099153-null-176648650588945-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486499099153",
      "target": "176648650588945",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "176648650588945-null-1766486518835774-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "176648650588945",
      "target": "1766486518835774",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486518835774-null-1766486569707311-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486518835774",
      "target": "1766486569707311",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486569707311-null-1766486596475632-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486569707311",
      "target": "1766486596475632",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486596475595-start-null-1766486604778830-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486596475595-start",
      "target": "1766486604778830",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486604778830-null-1766486596475759-end-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486604778830",
      "target": "1766486596475759-end",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486596475632-null-1766486716234432-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486596475632",
      "target": "1766486716234432",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486716234432-if-1766486660802820-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486716234432",
      "target": "1766486660802820",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": "if",
      "targetHandle": null
    },
    {
      "id": "1766486716234432-else-1766486669449200-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486716234432",
      "target": "1766486669449200",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": "else",
      "targetHandle": null
    },
    {
      "id": "1766486669449200-null-1766486729591154-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486669449200",
      "target": "1766486729591154",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    },
    {
      "id": "1766486660802820-null-1766486736290573-null",
      "data": {
        "isInLoop": false
      },
      "type": "custom",
      "style": {
        "stroke": "#94a3b8",
        "strokeWidth": 1.5
      },
      "source": "1766486660802820",
      "target": "1766486736290573",
      "zIndex": 0,
      "animated": false,
      "selected": false,
      "markerEnd": {
        "type": "arrowclosed",
        "color": "#94a3b8",
        "width": 16,
        "height": 16
      },
      "sourceHandle": null,
      "targetHandle": null
    }
  ],
  "nodes": [
    {
      "id": "1766486499099153",
      "data": {
        "desc": "",
        "type": "start",
        "title": "Start",
        "selected": false,
        "variables": []
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 42
      },
      "width": 240,
      "height": 42,
      "position": {
        "x": 50,
        "y": 50
      },
      "selected": false,
      "positionAbsolute": {
        "x": 50,
        "y": 50
      }
    },
    {
      "id": "176648650588945",
      "data": {
        "desc": "",
        "type": "tool-use",
        "title": "Tool Use",
        "tools": [
          "file_search"
        ],
        "prompt": "",
        "selected": false,
        "toolSettings": {
          "file_search": {
            "instructions": "测试rag\n"
          }
        }
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 101
      },
      "width": 240,
      "height": 101,
      "position": {
        "x": 362.467425981278,
        "y": 54.97682980197261
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 362.467425981278,
        "y": 54.97682980197261
      }
    },
    {
      "id": "1766486518835774",
      "data": {
        "desc": "",
        "type": "computer-use",
        "model": "openai-computer-use-preview",
        "title": "Computer Use",
        "selected": false,
        "task_tips": "随便干点啥",
        "instruction": "任务1"
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 115
      },
      "width": 240,
      "height": 115,
      "position": {
        "x": 672.94216200124,
        "y": 52.25509584016356
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 672.94216200124,
        "y": 52.25509584016356
      }
    },
    {
      "id": "1766486569707311",
      "data": {
        "desc": "",
        "type": "human-in-the-loop",
        "title": "Human in the Loop",
        "selected": false,
        "human_task_query": "测试"
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 101
      },
      "width": 240,
      "height": 101,
      "position": {
        "x": 982.3018669512585,
        "y": 51.66942473575982
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 982.3018669512585,
        "y": 51.66942473575982
      }
    },
    {
      "id": "1766486596475632",
      "data": {
        "desc": "",
        "type": "loop",
        "title": "Loop",
        "selected": false,
        "max_iterations": 10
      },
      "type": "custom",
      "style": {
        "width": 758,
        "height": 400,
        "zIndex": -1
      },
      "width": 758,
      "height": 400,
      "position": {
        "x": 1311.9782948354075,
        "y": 28.695457635819082
      },
      "selected": false,
      "positionAbsolute": {
        "x": 1311.9782948354075,
        "y": 28.695457635819082
      }
    },
    {
      "id": "1766486596475595-start",
      "data": {
        "desc": "",
        "type": "loop-start",
        "title": "Start",
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 96,
        "height": 42
      },
      "width": 96,
      "extent": "parent",
      "height": 42,
      "position": {
        "x": 50,
        "y": 150
      },
      "selected": false,
      "parentNode": "1766486596475632",
      "sourcePosition": "right",
      "positionAbsolute": {
        "x": 1294.2050918905825,
        "y": 129.30142837094655
      }
    },
    {
      "id": "1766486596475759-end",
      "data": {
        "desc": "",
        "type": "loop-end",
        "title": "Loop End",
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 121,
        "height": 42
      },
      "width": 121,
      "extent": "parent",
      "height": 42,
      "position": {
        "x": 600,
        "y": 150
      },
      "selected": false,
      "parentNode": "1766486596475632",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 1844.2050918905825,
        "y": 129.30142837094655
      }
    },
    {
      "id": "1766486604778830",
      "data": {
        "desc": "",
        "type": "computer-use",
        "model": "openai-computer-use-preview",
        "title": "Computer Use",
        "selected": false,
        "task_tips": "",
        "instruction": "",
        "steps": [{"timestamp": "01:02", "action": "点击开始按钮"}]
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 275
      },
      "width": 240,
      "extent": "parent",
      "height": 275,
      "position": {
        "x": 248.11884467935988,
        "y": 80.40888484979246
      },
      "selected": false,
      "parentNode": "1766486596475632",
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 248.11884467935988,
        "y": 80.40888484979246
      }
    },
    {
      "id": "1766486660802820",
      "data": {
        "desc": "",
        "type": "tool-use",
        "title": "Tool Use",
        "prompt": "",
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 101
      },
      "width": 240,
      "height": 101,
      "position": {
        "x": 2518.111567582294,
        "y": 96.46866058064415
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 2518.111567582294,
        "y": 96.46866058064415
      }
    },
    {
      "id": "1766486669449200",
      "data": {
        "desc": "",
        "type": "tool-use",
        "title": "Tool Use",
        "prompt": "",
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 101
      },
      "width": 240,
      "height": 101,
      "position": {
        "x": 2537.096711997374,
        "y": 223.43145036544556
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 2537.096711997374,
        "y": 223.43145036544556
      }
    },
    {
      "id": "1766486716234432",
      "data": {
        "desc": "",
        "type": "if-else",
        "title": "IF / ELSE",
        "selected": false,
        "conditions": [
          {
            "label": "if",
            "expression": "case 1"
          }
        ]
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 188
      },
      "width": 240,
      "height": 188,
      "position": {
        "x": 2184.989044633154,
        "y": 72.34599512570642
      },
      "selected": false,
      "sourcePosition": "right",
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 2184.989044633154,
        "y": 72.34599512570642
      }
    },
    {
      "id": "1766486729591154",
      "data": {
        "desc": "",
        "type": "end",
        "title": "End",
        "outputs": [],
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 42
      },
      "width": 240,
      "height": 42,
      "position": {
        "x": 2827.111425076497,
        "y": 273.3682072501876
      },
      "selected": false,
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 2827.111425076497,
        "y": 273.3682072501876
      }
    },
    {
      "id": "1766486736290573",
      "data": {
        "desc": "",
        "type": "end",
        "title": "End",
        "outputs": [],
        "selected": false
      },
      "type": "custom",
      "style": {
        "width": 240,
        "height": 42
      },
      "width": 240,
      "height": 42,
      "position": {
        "x": 2822.5166316565087,
        "y": 124.03742110057298
      },
      "selected": false,
      "targetPosition": "left",
      "positionAbsolute": {
        "x": 2822.5166316565087,
        "y": 124.03742110057298
      }
    }
  ],
  "viewport": {
    "x": 0,
    "y": 0,
    "zoom": 1
  }
}




