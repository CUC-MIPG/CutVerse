# Demo Analyze API 设计方案

## 1. 概述

本文档描述 "Create Agent from Demonstration" 功能中 **Analyze 接口** 的设计方案。该功能允许用户上传一段录屏视频，系统分析后自动生成可执行的工作流（ReactFlow 格式）。

### 1.1 整体流程

```
┌─────────────┐    ┌─────────────┐    ┌─────────────────┐
│  Frontend   │───▶│   Backend   │───▶│   Demo Parser   │
│  (React)    │    │  (FastAPI)  │    │   (Orchestrator)│
└─────────────┘    └─────────────┘    └─────────────────┘
      │                   │                    │
      │  1. Upload Video  │                    │
      │──────────────────▶│                    │
      │                   │                    │
      │  2. Analyze       │                    │
      │──────────────────▶│  3. Call Parser   │
      │                   │───────────────────▶│
      │                   │                    │
      │  4. Poll Progress │  5. Get Progress   │
      │──────────────────▶│───────────────────▶│
      │                   │                    │
      │  6. Get Trace     │  7. Get Trace      │
      │──────────────────▶│───────────────────▶│
      │                   │                    │
      │  8. ReactFlow JSON│                    │
      │◀──────────────────│                    │
```

### 1.2 设计原则

1. **一个 Milestone 对应一个 Computer-Use 节点**：将分析结果按 milestone 分组，每个 milestone 生成一个独立的 `computer-use` 节点
2. **保留完整 Trace Info**：在节点的 `trace_info` 字段中保存视频 URL、封面图、用户 ID 等元信息
3. **保留 Detailed Steps**：每个节点包含该 milestone 下所有步骤的详细信息

---

## 2. Demo Parser 现有接口梳理

### 2.1 服务列表

| 服务 | 端口 | 说明 |
|------|------|------|
| Gateway | 8000 | API 网关，路由请求到各服务 |
| Video Service | 8001 | 视频处理（元数据、帧提取） |
| Icon Matcher Service | 8002 | 图标匹配 |
| Action Detection Service | 8004 | 动作检测 |
| Trace Service | 8005 | Trace 提取和处理 |
| LLM Service | 8006 | LLM 调用（caption 生成） |
| Orchestrator Service | 8008 | **主服务**：协调整个分析流程 |
| Generate Milestone Service | 8009 | Milestone 生成 |
| Trace Hierarchy Service | 8010 | Trace 层级结构构建 |

### 2.2 Orchestrator Service 接口

**文件**: `demo_parser/demo_parser_services/services/orchestrator_service/app.py`

#### `GET /health`
健康检查

#### `POST /api/v1/orchestrator/parse`
**用途**: 同步解析视频（会阻塞直到完成）

**请求**:
```json
{
  "user_id": "string",
  "trace_id": "string", 
  "video_url": "string",
  "overall_task_description": "string",
  "parser_domain": "default",
  "prompt_software_name": "default",
  "icon_domain": null,
  "debug": false,
  "sam_all": false
}
```

**响应**:
```json
{
  "status": "success",
  "data": {
    "task_description": "...",
    "trajectory": [...]
  }
}
```

### 2.3 Trace Hierarchy Service 接口

**文件**: `demo_parser/demo_parser_services/services/trace_hierarchy_service/app.py`

#### `POST /api/v1/trace/hierarchy`
**用途**: 为 trace 生成 milestone 层级结构

**请求**:
```json
{
  "trace_file": "/path/to/trace.json",
  "overwrite": false,
  "llm": "gpt-4o-mini"
}
```

**响应**:
```json
{
  "status": "success",
  "message": "Hierarchy built successfully",
  "data": {
    "updated_trace_path": "/path/to/trace_with_milestones.json",
    "todo_md_path": "/path/to/milestones.md",
    "hierarchy_output_dir": "/path/to/output"
  }
}
```

### 2.4 其他相关接口

#### Video Service
- `POST /api/v1/video/metadata` - 获取视频元数据
- `POST /api/v1/video/extract_frames` - 提取视频帧
- `POST /api/v1/video/grab_frame` - 抓取单帧

#### Trace Service
- `POST /api/v1/trace/extract` - 提取 trace
- `POST /api/v1/trace/process` - 处理 trace

#### Generate Milestone Service
- `POST /api/v1/generate_todo` - 生成 milestone todo 列表

### 2.5 Milestone 数据结构

经过 `trace_hierarchy_service` 处理后，trajectory 中会插入 milestone 标记：

```json
{
  "trajectory": [
    {
      "milestone": {
        "milestone_name": "Open YouTube",
        "milestone_description": "Open YouTube",
        "idx": "1"
      }
    },
    {
      "step_idx": 1,
      "caption": { "action": "Click on Google" },
      "time_info": {...}
    },
    {
      "step_idx": 2,
      "caption": { "action": "Click search bar" },
      "time_info": {...}
    },
    {
      "milestone": {
        "milestone_name": "Search for Liziqi",
        "milestone_description": "Search for Liziqi",
        "idx": "2"
      }
    },
    {
      "step_idx": 3,
      "caption": { "action": "Type liziqi" },
      "time_info": {...}
    }
  ]
}
```

---

## 3. 现有实现分析

### 2.1 Frontend 调用链

**文件**: `frontend/src/features/workflow/services/workflowAnalyze.ts`

现有接口定义：

```typescript
// 请求
interface AnalyzeWorkflowVideoRequest {
  app_id: string;           // workflow ID
  s3_key: string;           // 视频在 S3 的 key
  task_description: string; // 任务描述
}

// 响应
interface AnalyzeWorkflowVideoResponse {
  status: string;
  task_id: string;
  efs_output_dir?: string;
}
```

### 2.2 Backend 现有实现

**文件**: `backend/app/api/v1/endpoints/files_upload.py`

Backend 通过 `DemoParserClient` 调用 Demo Parser：

```python
class DemoParserClient:
    def analyze(self, app_id, video_url, task_description) -> dict
    def get_progress(self, app_id) -> dict
    def get_trace(self, app_id, domain) -> dict
```

### 2.3 Demo Parser 现有输出格式

**文件**: `demo_parser/demo_parser_services/services/orchestrator_service/app.py`

Orchestrator 输出的 `trajectory` 格式：

```json
{
  "task_description": "Log in to the Star Rail game",
  "user_id": "tester",
  "trace_id": "case_xxx",
  "video_url": "...",
  "trajectory": [
    {
      "step_idx": 1,
      "caption": {
        "screen_language": "Chinese",
        "observation_action_before": "...",
        "observation_action_after": "...",
        "think": "...",
        "action": "...",
        "expectation": "...",
        "is_icon": false
      },
      "icon_info": [],
      "time_info": {
        "start_time": 0.591,
        "end_time": 1.030,
        "current_action_trigger_timestamp": 0.591,
        "next_action_trigger_timestamp": 1.2,
        "last_action_trigger_timestamp": 0.491
      }
    }
  ]
}
```

---

## 4. 目标输出格式（ReactFlow Graph）

根据 `docs/reactflow-definition-format.md` 和 `frontend/src/features/workflow/types.ts`，目标输出格式为：

```typescript
interface Graph {
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
  viewport: Viewport;
}
```

### 4.1 节点生成策略：一个 Milestone 一个节点

**转换规则**：
1. 解析 trajectory 中的 milestone 标记
2. 将每个 milestone 下的 steps 归组
3. 每组生成一个 `computer-use` 节点
4. 节点的 `title` 使用 milestone 名称
5. 节点的 `detailed_steps` 包含该 milestone 下所有步骤

**示例**：
- Milestone 1: "Open YouTube" (包含 step 1-2) → 节点 1
- Milestone 2: "Search for Liziqi" (包含 step 3-5) → 节点 2
- Milestone 3: "Record in Excel" (包含 step 6-10) → 节点 3

### 4.2 Computer-Use Node 格式示例

```json
{
  "id": "cu_milestone_1",
  "type": "custom",
  "position": { "x": 100, "y": 300 },
  "positionAbsolute": { "x": 100, "y": 300 },
  "selected": false,
  "data": {
    "type": "computer-use",
    "title": "Open YouTube",
    "desc": "Milestone 1: Open YouTube (2 steps)",
    "selected": false,
    "instruction": "Open YouTube website",
    "task_tips": "",
    "model": "openai-computer-use-preview",
    "action_type": "gui",
    "steps": [
      "Click on Google",
      "Click search bar"
    ],
    "detailed_steps": [
      {
        "step_idx": 1,
        "milestone_step_idx": 1,
        "caption": {
          "screen_language": "English",
          "observation_action_before": "I see the browser...",
          "observation_action_after": "The search bar is focused...",
          "think": "I need to click on Google...",
          "action": "Click on Google",
          "expectation": "The Google homepage should open..."
        },
        "time_info": {
          "start_time": 0.5,
          "end_time": 1.2,
          "current_action_trigger_timestamp": 0.5,
          "next_action_trigger_timestamp": 1.5
        },
        "icon_info": []
      },
      {
        "step_idx": 2,
        "milestone_step_idx": 2,
        "caption": {...},
        "time_info": {...}
      }
    ],
    "trace_info": {
      "user_id": "user_123",
      "trace_id": "trace_456",
      "task_description": "Search Liziqi on YouTube and record views",
      "video_url": "s3://bucket/path/to/video.mkv",
      "video_url_externel": "https://cdn.example.com/video.mkv",
      "cover_img": "https://cdn.example.com/cover.jpg",
      "milestone_idx": 1,
      "milestone_name": "Open YouTube"
    }
  }
}
```

### 4.3 Edge 格式示例

```json
{
  "id": "start-cu_milestone_1",
  "type": "custom",
  "source": "start_xxx",
  "target": "cu_milestone_1",
  "sourceHandle": null,
  "targetHandle": null,
  "data": { "isInLoop": false },
  "zIndex": 0
}
```

### 4.4 完整 Graph 示例（3 个 Milestone）

```json
{
  "nodes": [
    {
      "id": "start_xxx",
      "type": "custom",
      "data": { "type": "start", "title": "Start", "variables": [] }
    },
    {
      "id": "cu_milestone_1",
      "type": "custom", 
      "data": { 
        "type": "computer-use", 
        "title": "Open YouTube",
        "detailed_steps": [...],
        "trace_info": { "milestone_idx": 1 }
      }
    },
    {
      "id": "cu_milestone_2",
      "type": "custom",
      "data": { 
        "type": "computer-use", 
        "title": "Search for Liziqi",
        "detailed_steps": [...],
        "trace_info": { "milestone_idx": 2 }
      }
    },
    {
      "id": "cu_milestone_3",
      "type": "custom",
      "data": { 
        "type": "computer-use", 
        "title": "Record in Excel",
        "detailed_steps": [...],
        "trace_info": { "milestone_idx": 3 }
      }
    },
    {
      "id": "end_xxx",
      "type": "custom",
      "data": { "type": "end", "title": "End" }
    }
  ],
  "edges": [
    { "source": "start_xxx", "target": "cu_milestone_1" },
    { "source": "cu_milestone_1", "target": "cu_milestone_2" },
    { "source": "cu_milestone_2", "target": "cu_milestone_3" },
    { "source": "cu_milestone_3", "target": "end_xxx" }
  ],
  "viewport": { "x": 0, "y": 0, "zoom": 1 }
}
```

---

## 5. 新增/修改的接口设计

### 5.1 Demo Parser 新增接口

在 `demo_parser/demo_parser_services/services/orchestrator_service/app.py` 中新增：

#### `POST /api/v1/orchestrator/analyze` (新增)

**用途**: 启动分析任务（异步），由 Backend 调用

**请求**:
```json
{
  "app_id": "workflow-uuid",
  "video_url": "https://cdn.example.com/video.mkv",
  "task_description": "用户描述的任务",
  "efs_domain": "test_space",
  "prompt_software_name": "default",
  "debug": false
}
```

**响应**:
```json
{
  "status": "processing",
  "task_id": "workflow-uuid",
  "efs_output_dir": "/path/to/output"
}
```

#### `POST /api/v1/orchestrator/progress` (新增)

**用途**: 查询分析进度

**请求**:
```json
{
  "app_id": "workflow-uuid"
}
```

**响应**:
```json
{
  "current_stepId": 5,
  "total_action_num": 10,
  "running": "running",
  "error_info": null,
  "start_time": "2025-01-01T00:00:00Z",
  "end_time": null,
  "efs_domain": "test_space"
}
```

**running 状态**:
- `"waiting"`: 等待开始
- `"running"`: 处理中
- `"finished"`: 完成
- `"error"`: 出错

#### `POST /api/v1/orchestrator/trace` (新增)

**用途**: 获取分析结果，支持 ReactFlow 格式输出

**请求**:
```json
{
  "app_id": "workflow-uuid",
  "domain": "test_space",
  "output_format": "reactflow",
  "video_url_external": "https://cdn.example.com/video.mkv",
  "cover_img_url": "https://cdn.example.com/cover.jpg"
}
```

**参数说明**:
- `output_format`: `"raw"` 返回原始 trajectory，`"reactflow"` 返回 ReactFlow Graph
- `video_url_external`: 外部可访问的视频 URL（用于 trace_info）
- `cover_img_url`: 视频封面图 URL（可选）

**响应** (当 `output_format: "reactflow"`):
```json
{
  "status": "success",
  "graph": {
    "nodes": [...],
    "edges": [...],
    "viewport": { "x": 0, "y": 0, "zoom": 1 }
  },
  "trace_data": {
    "task_description": "...",
    "user_id": "...",
    "trace_id": "...",
    "trajectory": [...]
  }
}
```

---

## 6. 实现方案

### 6.1 修改点总览

| 位置 | 文件 | 修改类型 | 说明 |
|------|------|----------|------|
| Demo Parser | `orchestrator_service/converters/reactflow_converter.py` | **新增** | ReactFlow 转换器（核心逻辑） |
| Demo Parser | `orchestrator_service/app.py` | **修改** | 新增 `/analyze`, `/progress`, `/trace` 接口 |
| Backend | `services/demo_parser_client.py` | **修改** | 更新 `get_trace()` 方法 |
| Backend | `api/v1/endpoints/files_upload.py` | **修改** | 更新 trace 接口响应格式 |
| Frontend | `services/workflowAnalyze.ts` | **修改** | 更新类型定义 |
| Frontend | `WorkflowEditor.tsx` | **修改** | 处理新的响应格式 |
| Frontend | `utils/traceToGraph.ts` | **可删除** | 转换逻辑移至 Demo Parser |

### 6.2 Demo Parser 修改

#### 6.2.1 新增 ReactFlow Converter

**新增文件**: `demo_parser/demo_parser_services/services/orchestrator_service/converters/reactflow_converter.py`

**核心函数**:
```python
def trajectory_to_reactflow_graph(
    trajectory: List[Dict],
    task_description: str,
    video_url: str = None,
    video_url_external: str = None,
    cover_img_url: str = None,
    user_id: str = None,
    trace_id: str = None
) -> Dict[str, Any]:
    """
    将带 milestone 的 trajectory 转换为 ReactFlow Graph
    
    关键逻辑：
    1. 遍历 trajectory，识别 milestone 标记
    2. 将每个 milestone 下的 steps 归组
    3. 每组生成一个 computer-use 节点
    4. 生成 Start → [Milestone Nodes] → End 的边
    """
```

**转换逻辑伪代码**:
```python
def trajectory_to_reactflow_graph(...):
    nodes = []
    edges = []
    
    # 1. 创建 Start 节点
    start_node = create_start_node(task_description)
    nodes.append(start_node)
    
    # 2. 按 milestone 分组 steps
    milestones = group_steps_by_milestone(trajectory)
    
    # 3. 为每个 milestone 创建 computer-use 节点
    previous_node_id = start_node["id"]
    for milestone in milestones:
        cu_node = create_computer_use_node(
            milestone_name=milestone["name"],
            milestone_idx=milestone["idx"],
            steps=milestone["steps"],
            trace_info={
                "user_id": user_id,
                "trace_id": trace_id,
                "task_description": task_description,
                "video_url": video_url,
                "video_url_externel": video_url_external,
                "cover_img": cover_img_url,
                "milestone_idx": milestone["idx"],
                "milestone_name": milestone["name"]
            }
        )
        nodes.append(cu_node)
        edges.append(create_edge(previous_node_id, cu_node["id"]))
        previous_node_id = cu_node["id"]
    
    # 4. 创建 End 节点
    end_node = create_end_node()
    nodes.append(end_node)
    edges.append(create_edge(previous_node_id, end_node["id"]))
    
    return {"nodes": nodes, "edges": edges, "viewport": {...}}
```

#### 6.2.2 修改 Orchestrator app.py

**新增接口**:

```python
# 新增 Pydantic 模型
class AnalyzeRequest(BaseModel):
    app_id: str
    video_url: str
    task_description: str
    efs_domain: str = "test_space"
    prompt_software_name: str = "default"
    debug: bool = False

class ProgressRequest(BaseModel):
    app_id: str

class GetTraceRequest(BaseModel):
    app_id: str
    domain: str = "test_space"
    output_format: str = "reactflow"  # "raw" | "reactflow"
    video_url_external: str = None
    cover_img_url: str = None

# 新增接口
@app.post("/api/v1/orchestrator/analyze")
async def analyze(req: AnalyzeRequest):
    """启动异步分析任务"""
    # 启动后台任务，立即返回
    ...

@app.post("/api/v1/orchestrator/progress")
async def get_progress(req: ProgressRequest):
    """查询分析进度"""
    ...

@app.post("/api/v1/orchestrator/trace")
async def get_trace(req: GetTraceRequest):
    """获取分析结果"""
    # 读取 trace 文件
    trace_data = load_trace(req.app_id, req.domain)
    
    if req.output_format == "reactflow":
        graph = trajectory_to_reactflow_graph(
            trajectory=trace_data.get("trajectory", []),
            task_description=trace_data.get("task_description", ""),
            video_url=trace_data.get("video_url"),
            video_url_external=req.video_url_external,
            cover_img_url=req.cover_img_url,
            user_id=trace_data.get("user_id"),
            trace_id=trace_data.get("trace_id")
        )
        return {"status": "success", "graph": graph, "trace_data": trace_data}
    
    return {"status": "success", "trace_data": trace_data}
```

### 6.3 Backend 修改

#### 6.3.1 修改 DemoParserClient

**文件**: `backend/app/services/demo_parser_client.py`

```python
def get_trace(
    self, 
    app_id: str, 
    domain: str = "test_space", 
    output_format: str = "reactflow",
    video_url_external: str = None,
    cover_img_url: str = None
) -> Dict[str, Any]:
    """获取分析结果，支持 ReactFlow 格式"""
    url = f"{self.base_url}/api/v1/orchestrator/trace"
    payload = {
        "app_id": app_id,
        "domain": domain,
        "output_format": output_format,
        "video_url_external": video_url_external,
        "cover_img_url": cover_img_url
    }
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()
```

#### 6.3.2 修改 files_upload.py

**文件**: `backend/app/api/v1/endpoints/files_upload.py`

```python
class GetTraceRequest(BaseModel):
    app_id: str
    domain: Optional[str] = "test_space"
    video_url_external: Optional[str] = None  # 新增
    cover_img_url: Optional[str] = None       # 新增

@router.post("/files/analyze/workflow-video/trace")
def get_analyze_trace(body: GetTraceRequest, authorization: Optional[str] = Header(None)):
    # ... 验证逻辑 ...
    
    # 获取 CloudFront URL 作为 video_url_external
    video_url_external = body.video_url_external
    if not video_url_external:
        # 尝试从之前保存的信息中获取
        video_url_external = get_video_url_for_workflow(body.app_id)
    
    client = DemoParserClient(DEMO_PARSER_URL)
    result = client.get_trace(
        app_id=body.app_id,
        domain=body.domain or "test_space",
        output_format="reactflow",
        video_url_external=video_url_external,
        cover_img_url=body.cover_img_url
    )
    
    return {
        "status": "success",
        "graph": result.get("graph"),
        "trace_data": result.get("trace_data")
    }
```

### 6.4 Frontend 修改

#### 6.4.1 更新类型定义

**文件**: `frontend/src/features/workflow/services/workflowAnalyze.ts`

```typescript
export interface GetTraceRequest {
  app_id: string;
  domain?: string;
  video_url_external?: string;
  cover_img_url?: string;
}

export interface GetTraceResponse {
  status: string;
  graph: Graph;           // ReactFlow Graph 格式
  trace_data?: TraceData; // 原始 trace 数据
}

interface TraceData {
  task_description: string;
  user_id: string;
  trace_id: string;
  video_url: string;
  trajectory: any[];
}
```

#### 6.4.2 修改 WorkflowEditor

**文件**: `frontend/src/features/workflow/components/WorkflowEditor/WorkflowEditor.tsx`

```typescript
// 分析完成后获取结果
const handleAnalyzeComplete = async () => {
  const result = await getAnalyzeTrace({ 
    app_id: workflowId,
    video_url_external: uploadedVideoUrl  // 传入之前上传的视频 URL
  });
  
  if (result.graph) {
    // 直接使用返回的 ReactFlow Graph
    setNodes(result.graph.nodes);
    setEdges(result.graph.edges);
    
    // 保存到数据库
    await updateWorkflowDefinition(workflowId, result.graph);
    
    // 标记为已初始化
    setIsInitialized(true);
  }
};
```

#### 6.4.3 可删除的文件

**文件**: `frontend/src/features/workflow/utils/traceToGraph.ts`

此文件的转换逻辑已移至 Demo Parser，可以删除或保留作为备用。

---

## 7. 数据流总结

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              完整数据流                                        │
└──────────────────────────────────────────────────────────────────────────────┘

1. [Frontend] 用户上传视频 → S3
   └─ 返回 s3_key, preview_url (CloudFront URL)

2. [Frontend] 调用 Backend `/files/analyze/workflow-video`
   └─ 请求: { app_id, s3_key, task_description }

3. [Backend] 调用 Demo Parser `/api/v1/orchestrator/analyze`
   └─ 请求: { app_id, video_url, task_description, efs_domain }

4. [Demo Parser] 开始异步处理
   ├─ 下载视频
   ├─ 解析操作日志
   ├─ 生成 trajectory (action captions)
   └─ 调用 trace_hierarchy_service 生成 milestones

5. [Frontend] 轮询 Backend `/files/analyze/workflow-video/progress`
   └─ 响应: { running, current_stepId, total_action_num }

6. [Backend] 转发到 Demo Parser `/api/v1/orchestrator/progress`

7. [Frontend] 处理完成后，调用 Backend `/files/analyze/workflow-video/trace`
   └─ 请求: { app_id, video_url_external, cover_img_url }

8. [Backend] 调用 Demo Parser `/api/v1/orchestrator/trace`
   └─ 请求: { app_id, domain, output_format: "reactflow", video_url_external }

9. [Demo Parser] ReactFlow Converter 转换
   ├─ 读取带 milestone 的 trajectory
   ├─ 按 milestone 分组 steps
   ├─ 每个 milestone → 一个 computer-use 节点
   └─ 生成 Start → [Milestone Nodes] → End

10. [Demo Parser] 返回 ReactFlow Graph
    └─ 响应: { status, graph: { nodes, edges, viewport }, trace_data }

11. [Backend] 转发给 Frontend
    └─ 可选：持久化到 Supabase workflow_demonstrations 表

12. [Frontend] 直接使用 Graph 渲染工作流
    ├─ setNodes(graph.nodes)
    ├─ setEdges(graph.edges)
    └─ 保存到 workflows.definition
```

---

## 8. 实现优先级

| 优先级 | 任务 | 位置 | 预估工作量 |
|--------|------|------|------------|
| **P0** | 实现 ReactFlow Converter（含 milestone 分组） | demo_parser | 2h |
| **P0** | 新增 `/analyze`, `/progress`, `/trace` 接口 | demo_parser | 1h |
| **P1** | 更新 `DemoParserClient` | backend | 0.5h |
| **P1** | 更新 `get_analyze_trace` 接口 | backend | 0.5h |
| **P2** | 更新 Frontend 类型定义 | frontend | 0.5h |
| **P2** | 修改 WorkflowEditor 处理逻辑 | frontend | 1h |
| **P3** | 删除/重构 `traceToGraph.ts` | frontend | 0.5h |

**总预估**: 6 小时

---

## 9. 待确认事项

1. ✅ **节点粒度**: 一个 milestone 一个节点

2. ✅ **Trace Info**: 保存完整信息
   - `video_url`: S3 内部 URL
   - `video_url_externel`: CloudFront 外部 URL
   - `cover_img`: 视频封面图 URL
   - `milestone_idx`: milestone 索引
   - `milestone_name`: milestone 名称

3. **错误处理**: 
   - 分析失败时 `running: "error"`, `error_info` 包含错误信息
   - Frontend 显示错误提示，允许重试

4. ✅ **封面图生成**: 
   - 从每个 milestone 的 steps 中随机选择一个时间戳
   - 保存在 `trace_info.cover_frame_timestamp` 字段
   - 前端可根据此时间戳从视频中提取封面图

---

## 10. 附录

### 10.1 相关文件路径

**Frontend**:
- `frontend/src/features/workflow/services/workflowAnalyze.ts` - API 调用
- `frontend/src/features/workflow/components/WorkflowEditor/WorkflowEditor.tsx` - 编辑器组件
- `frontend/src/features/workflow/types.ts` - 类型定义
- `frontend/src/features/workflow/utils/traceToGraph.ts` - 现有转换逻辑（可删除）

**Backend**:
- `backend/app/api/v1/endpoints/files_upload.py` - 文件上传和分析接口
- `backend/app/services/demo_parser_client.py` - Demo Parser 客户端

**Demo Parser**:
- `demo_parser/demo_parser_services/services/orchestrator_service/app.py` - 主服务
- `demo_parser/demo_parser_services/services/trace_hierarchy_service/` - Milestone 生成
- `demo_parser/demo_parser_services/services/generate_milestone/` - Todo 生成
- `demo_parser/demo_parser_services/gateway/app.py` - API 网关

### 10.2 参考文档

- `docs/reactflow-definition-format.md` - ReactFlow 格式规范
- `demo_parser/demo_parser_services/README.md` - Demo Parser 文档
- `demo_parser/demo_parser_services/DEMO_PARSER_WORKFLOW.md` - 工作流文档

