# AutoCAD Controller 重构规划

> 基于 PPT Controller 架构，支持 AI Agent 驱动的 AutoCAD 自动化

## 1. 重构目标

### 1.1 核心目标

1. **统一 Action 类型**：支持 JSON 图纸、COM Command、Python 代码三种执行方式
2. **与 PPT Controller 对齐**：采用相同的异步架构和接口设计
3. **支持 AI Agent**：提供 `get_snapshot()` 和 `step()` 核心接口
4. **参数化标准件**：支持 Skills 定义的标准件库调用

### 1.2 非目标

- ❌ 不修改 Skills 文件（在另一个对话中处理）
- ❌ 不实现 Dynamo 集成（COM API 已足够）
- ❌ 不支持并发（AutoCAD 单实例）

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        AI Agent (云端)                           │
│                                                                  │
│   "帮我画一个 DN200 法兰连接 U型渠"                               │
│                                                                  │
└─────────────────────────┬───────────────────────────────────────┘
                          │ HTTP API
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Backend (云端)                              │
│                                                                  │
│   - 读取 Skills 获取标准件参数                                    │
│   - 生成 Action 指令                                             │
│   - 调用 Local Engine API                                        │
│                                                                  │
└─────────────────────────┬───────────────────────────────────────┘
                          │ HTTP API
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Local Engine (本地)                           │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                  AutoCAD Controller                      │    │
│  │                                                          │    │
│  │   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │    │
│  │   │ JSON 图纸    │  │ COM Command  │  │ Python 代码  │  │    │
│  │   │ Action       │  │ Action       │  │ Action       │  │    │
│  │   └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │    │
│  │          │                 │                 │          │    │
│  │          └─────────────────┼─────────────────┘          │    │
│  │                            ▼                            │    │
│  │                  ┌──────────────────┐                   │    │
│  │                  │   COM 执行层     │                   │    │
│  │                  │  (pythoncom)     │                   │    │
│  │                  └──────────────────┘                   │    │
│  └─────────────────────────────┬───────────────────────────┘    │
└────────────────────────────────┼────────────────────────────────┘
                                 │ COM API
                                 ▼
                    ┌──────────────────────┐
                    │      AutoCAD         │
                    │      (本地)          │
                    └──────────────────────┘
```

### 2.2 Action 类型设计

```
┌─────────────────────────────────────────────────────────────────┐
│                      三种 Action 类型                            │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Action 1: draw_from_json                                │    │
│  │                                                          │    │
│  │  输入: JSON 图纸数据                                      │    │
│  │  用途: 从模板/标准件生成图纸                              │    │
│  │  覆盖: 创建类任务 (~40%)                                  │    │
│  │                                                          │    │
│  │  {                                                       │    │
│  │    "action": "draw_from_json",                           │    │
│  │    "data": {                                             │    │
│  │      "layer_colors": {...},                              │    │
│  │      "elements": {                                       │    │
│  │        "lines": [...],                                   │    │
│  │        "circles": [...],                                 │    │
│  │        "dimensions": [...]                               │    │
│  │      }                                                   │    │
│  │    }                                                     │    │
│  │  }                                                       │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Action 2: execute_command                               │    │
│  │                                                          │    │
│  │  输入: AutoCAD 命令字符串                                 │    │
│  │  用途: 执行原生 AutoCAD 命令                              │    │
│  │  覆盖: 简单操作 (~20%)                                    │    │
│  │                                                          │    │
│  │  {                                                       │    │
│  │    "action": "execute_command",                          │    │
│  │    "command": "ZOOM E\n"                                 │    │
│  │  }                                                       │    │
│  │                                                          │    │
│  │  或 AutoLISP:                                            │    │
│  │  {                                                       │    │
│  │    "action": "execute_command",                          │    │
│  │    "command": "(command \"LINE\" \"0,0\" \"100,100\" \"\")" │    │
│  │  }                                                       │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │  Action 3: execute_python                                │    │
│  │                                                          │    │
│  │  输入: Python COM 代码                                    │    │
│  │  用途: 复杂操作、修改实体、查询属性                        │    │
│  │  覆盖: 高级任务 (~35%)                                    │    │
│  │                                                          │    │
│  │  {                                                       │    │
│  │    "action": "execute_python",                           │    │
│  │    "code": "                                             │    │
│  │      # 获取选中实体并修改                                 │    │
│  │      entity = doc.HandleToObject('2F8')                  │    │
│  │      entity.TextString = '新文字'                         │    │
│  │      entity.Height = 5.0                                 │    │
│  │    ",                                                    │    │
│  │    "timeout": 30                                         │    │
│  │  }                                                       │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  总覆盖率: ~95% AutoCAD 任务                                     │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. 新 Controller 接口设计

### 3.1 核心接口（参照 PPT Controller）

```python
class AutoCADController:
    """
    AutoCAD Controller - 参照 PPT Controller 架构
    
    混合架构：
    - 对外暴露异步接口（与 FastAPI 兼容）
    - 内部使用同步实现（COM 稳定性）
    - 通过线程池桥接
    """
    
    # ==================== 状态管理 ====================
    
    async def get_status(self) -> Dict[str, Any]:
        """
        检查 AutoCAD 是否运行，获取当前图纸信息
        
        Returns:
            {
                "running": bool,
                "has_document": bool,
                "document_info": {
                    "name": str,
                    "path": str,
                    "saved": bool,
                    "entity_count": int,
                    "layer_count": int
                } or None
            }
        """
    
    async def open_drawing(
        self, 
        file_path: str, 
        read_only: bool = False
    ) -> Dict[str, Any]:
        """
        打开 AutoCAD 图纸
        
        Returns:
            {
                "success": bool,
                "document_info": {...} or None,
                "error": str or None
            }
        """
    
    async def close_drawing(self, save: bool = False) -> Dict[str, Any]:
        """
        关闭当前图纸
        
        Returns:
            {
                "success": bool,
                "closed_document": str or None,
                "error": str or None
            }
        """
    
    async def new_drawing(self, template: str = None) -> Dict[str, Any]:
        """
        创建新图纸
        
        Args:
            template: 模板文件路径（可选）
        """
    
    # ==================== 快照（核心） ====================
    
    async def get_snapshot(
        self,
        include_content: bool = True,
        include_screenshot: bool = True,
        only_visible: bool = False,
        max_entities: int = None
    ) -> Dict[str, Any]:
        """
        获取当前图纸快照（核心接口）
        
        Args:
            include_content: 是否包含图纸内容（实体数据）
            include_screenshot: 是否包含截图
            only_visible: 是否只提取当前视图可见的实体
            max_entities: 最大实体数量限制
        
        Returns:
            {
                "document_info": {
                    "name": str,
                    "path": str,
                    "saved": bool,
                    "entity_count": int,
                    "layer_count": int,
                    "bounds": {"min": [x,y], "max": [x,y]}
                },
                "content": {                    # 如果 include_content=True
                    "layer_colors": {...},
                    "elements": {
                        "lines": [...],
                        "circles": [...],
                        "arcs": [...],
                        "polylines": [...],
                        "texts": [...],
                        "dimensions": [...]
                    },
                    "summary": {
                        "total_count": int,
                        "by_type": {...}
                    }
                },
                "screenshot": "base64..."       # 如果 include_screenshot=True
            }
        """
    
    # ==================== 执行操作（核心） ====================
    
    async def step(
        self,
        action: str,
        data: Dict[str, Any] = None,
        code: str = None,
        command: str = None,
        timeout: int = 60,
        return_screenshot: bool = True
    ) -> Dict[str, Any]:
        """
        执行操作并返回更新后的快照（核心接口）
        
        Args:
            action: 操作类型
                - "draw_from_json": 从 JSON 数据绘制
                - "execute_command": 执行 AutoCAD 命令
                - "execute_python": 执行 Python COM 代码
                - "modify_entities": 批量修改实体
            data: JSON 图纸数据（用于 draw_from_json）
            code: Python 代码（用于 execute_python）
            command: AutoCAD 命令（用于 execute_command）
            timeout: 超时时间（秒）
            return_screenshot: 是否返回截图
        
        Returns:
            {
                "execution": {
                    "success": bool,
                    "output": str,
                    "error": str or None,
                    "entities_created": int,    # 新创建的实体数
                    "entities_modified": int,   # 修改的实体数
                    "entities_deleted": int     # 删除的实体数
                },
                "snapshot": {...}               # 更新后的快照
            }
        """
    
    # ==================== 标准件绘制 ====================
    
    async def draw_standard_part(
        self,
        part_type: str,
        parameters: Dict[str, Any] = None,
        preset: str = None,
        position: Tuple[float, float] = (0, 0)
    ) -> Dict[str, Any]:
        """
        绘制参数化标准件
        
        Args:
            part_type: 标准件类型（如 "flange", "u_channel", "bolt"）
            parameters: 自定义参数
            preset: 预设规格（如 "DN200"）
            position: 插入位置
        
        Returns:
            {
                "success": bool,
                "part_type": str,
                "parameters_used": {...},
                "entities_created": int,
                "handles": [...]               # 创建的实体句柄列表
            }
        """
    
    async def draw_assembly(
        self,
        assembly_type: str,
        parameters: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        绘制组合件（多个标准件的组合）
        
        Args:
            assembly_type: 组合类型（如 "pipe_connection", "pump_station"）
            parameters: 组合参数
        """
    
    async def list_standard_parts(self) -> Dict[str, Any]:
        """
        列出所有可用的标准件及其参数
        
        Returns:
            {
                "parts": [
                    {
                        "type": "flange",
                        "description": "法兰盘",
                        "parameters": {...schema...},
                        "presets": ["DN50", "DN80", "DN100", ...]
                    },
                    ...
                ]
            }
        """
    
    # ==================== 实体操作 ====================
    
    async def modify_entities(
        self,
        operations: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        批量修改实体（已有实现，保留）
        
        Args:
            operations: [
                {
                    "handle": "2F8",
                    "action": "modify|delete|move|copy",
                    "properties": {...},
                    "delta": [dx, dy, dz]
                },
                ...
            ]
        """
    
    async def select_entities(
        self,
        selection_type: str = "all",
        filter: Dict[str, Any] = None,
        bounds: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        选择实体
        
        Args:
            selection_type: "all" | "window" | "crossing" | "filter"
            filter: 过滤条件 {"layer": "xxx", "type": "AcDbLine"}
            bounds: 选择范围 {"min": [x,y], "max": [x,y]}
        
        Returns:
            {
                "count": int,
                "handles": [...],
                "entities": [...]              # 实体详情
            }
        """
    
    # ==================== 视图操作 ====================
    
    async def zoom(
        self,
        zoom_type: str = "extents",
        center: Tuple[float, float] = None,
        scale: float = None,
        bounds: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        视图缩放
        
        Args:
            zoom_type: "extents" | "window" | "scale" | "center"
        """
    
    async def pan(
        self,
        delta: Tuple[float, float]
    ) -> Dict[str, Any]:
        """视图平移"""
```

### 3.2 文件结构

```
controllers/autocad/
├── __init__.py                 # 导出 AutoCADController
├── controller.py               # 新的主控制器（重构）
├── actions/                    # Action 处理器
│   ├── __init__.py
│   ├── json_drawer.py          # draw_from_json 实现
│   ├── command_executor.py     # execute_command 实现
│   ├── python_executor.py      # execute_python 实现
│   └── entity_modifier.py      # modify_entities 实现
├── templates/                  # 参数化模板
│   ├── __init__.py
│   ├── base.py                 # ParametricTemplate 基类
│   ├── registry.py             # 模板注册表
│   ├── mechanical/             # 机械类标准件
│   │   ├── __init__.py
│   │   ├── flange.py
│   │   ├── bolt.py
│   │   └── bearing.py
│   └── hydraulic/              # 水利类标准件
│       ├── __init__.py
│       ├── u_channel.py
│       ├── pipe.py
│       └── valve.py
├── utils/                      # 工具函数
│   ├── __init__.py
│   ├── com_helpers.py          # COM 辅助函数（vtPoint 等）
│   ├── screenshot.py           # 截图功能
│   └── geometry.py             # 几何计算
├── api.py                      # FastAPI 路由（保留并扩展）
│
├── # === 保留的现有文件 ===
├── drawing_replicator.py       # 保留，被 json_drawer 调用
├── drawing_exporter.py         # 保留，被 get_snapshot 调用
└── get_drawing_info.py         # 保留，被 get_status 调用
```

---

## 4. API 设计

### 4.1 新增 API 端点

```python
# api.py 新增端点

# ==================== 状态 ====================

@router.get("/status")
async def get_status():
    """获取 AutoCAD 状态"""

@router.post("/open")
async def open_drawing(file_path: str, read_only: bool = False):
    """打开图纸"""

@router.post("/close")
async def close_drawing(save: bool = False):
    """关闭图纸"""

@router.post("/new")
async def new_drawing(template: str = None):
    """新建图纸"""

# ==================== 快照 ====================

@router.get("/snapshot")
async def get_snapshot(
    include_content: bool = True,
    include_screenshot: bool = True,
    only_visible: bool = False
):
    """获取图纸快照"""

# ==================== 执行（核心） ====================

@router.post("/step")
async def step(request: StepRequest):
    """
    执行操作并返回快照
    
    请求体:
    {
        "action": "draw_from_json" | "execute_command" | "execute_python",
        "data": {...},           // 用于 draw_from_json
        "code": "...",           // 用于 execute_python
        "command": "...",        // 用于 execute_command
        "timeout": 60,
        "return_screenshot": true
    }
    """

# ==================== 标准件 ====================

@router.get("/standard_parts")
async def list_standard_parts():
    """列出所有标准件"""

@router.post("/standard_parts/{part_type}/draw")
async def draw_standard_part(
    part_type: str,
    parameters: dict = None,
    preset: str = None
):
    """绘制标准件"""

@router.post("/assemblies/{assembly_type}/draw")
async def draw_assembly(assembly_type: str, parameters: dict):
    """绘制组合件"""

# ==================== 保留的现有端点 ====================

@router.post("/execute_drawing")          # 保留
@router.get("/visible_drawing_data")      # 保留
@router.post("/modify_entities")          # 保留
```

### 4.2 请求/响应模型

```python
# models.py

from pydantic import BaseModel
from typing import Dict, Any, List, Optional, Literal

class StepRequest(BaseModel):
    """step 接口请求"""
    action: Literal["draw_from_json", "execute_command", "execute_python", "modify_entities"]
    data: Optional[Dict[str, Any]] = None      # 用于 draw_from_json
    code: Optional[str] = None                  # 用于 execute_python
    command: Optional[str] = None               # 用于 execute_command
    operations: Optional[List[Dict]] = None     # 用于 modify_entities
    timeout: int = 60
    return_screenshot: bool = True

class StepResponse(BaseModel):
    """step 接口响应"""
    execution: Dict[str, Any]
    snapshot: Dict[str, Any]

class StandardPartRequest(BaseModel):
    """标准件绘制请求"""
    parameters: Optional[Dict[str, Any]] = None
    preset: Optional[str] = None
    position: tuple = (0, 0)

class SnapshotResponse(BaseModel):
    """快照响应"""
    document_info: Dict[str, Any]
    content: Optional[Dict[str, Any]] = None
    screenshot: Optional[str] = None
```

---

## 5. Skills 方案设计

> 注意：Skills 文件不在 Local Engine 中修改，此处只是方案设计

### 5.1 Skills 目录结构

```
.cursor/skills/
├── autocad/
│   ├── SKILL.md                    # AutoCAD 总入口
│   │
│   ├── standard-parts/             # 标准件库
│   │   ├── SKILL.md               # 标准件总览
│   │   │
│   │   ├── mechanical/            # 机械类
│   │   │   ├── flange.md          # 法兰 - 参数、规格、调用方式
│   │   │   ├── bolt.md            # 螺栓
│   │   │   ├── nut.md             # 螺母
│   │   │   ├── washer.md          # 垫圈
│   │   │   ├── bearing.md         # 轴承
│   │   │   ├── gear.md            # 齿轮
│   │   │   ├── shaft.md           # 轴
│   │   │   └── key.md             # 键
│   │   │
│   │   ├── hydraulic/             # 水利类
│   │   │   ├── u-channel.md       # U型渠
│   │   │   ├── trapezoidal-channel.md  # 梯形渠
│   │   │   ├── pipe.md            # 管道
│   │   │   ├── elbow.md           # 弯头
│   │   │   ├── tee.md             # 三通
│   │   │   ├── valve.md           # 阀门
│   │   │   ├── gate.md            # 闸门
│   │   │   └── weir.md            # 堰
│   │   │
│   │   ├── structural/            # 结构类
│   │   │   ├── i-beam.md          # 工字钢
│   │   │   ├── h-beam.md          # H型钢
│   │   │   ├── channel.md         # 槽钢
│   │   │   ├── angle.md           # 角钢
│   │   │   ├── column.md          # 柱
│   │   │   ├── beam.md            # 梁
│   │   │   └── foundation.md      # 基础
│   │   │
│   │   └── electrical/            # 电气类
│   │       ├── conduit.md         # 线管
│   │       ├── cable-tray.md      # 电缆桥架
│   │       └── junction-box.md    # 接线盒
│   │
│   ├── assemblies/                 # 组合模板
│   │   ├── SKILL.md               # 组合总览
│   │   ├── pipe-connection.md     # 管道连接（法兰+管道+垫片）
│   │   ├── bolted-joint.md        # 螺栓连接（螺栓+螺母+垫圈）
│   │   ├── pump-station.md        # 泵站布置
│   │   ├── channel-system.md      # 渠道系统
│   │   └── steel-frame.md         # 钢结构框架
│   │
│   └── standards/                  # 行业规范
│       ├── SKILL.md               # 规范总览
│       ├── gb-mechanical.md       # 国标-机械制图
│       ├── gb-hydraulic.md        # 国标-水利制图
│       ├── gb-structural.md       # 国标-结构制图
│       ├── iso-drawing.md         # ISO 制图规范
│       └── layer-standards.md     # 图层规范
```

### 5.2 标准件 Skill 模板

```markdown
# {标准件名称}

## 概述
{简要描述标准件的用途和特点}

## 参数说明

| 参数名 | 类型 | 说明 | 默认值 | 范围/约束 |
|--------|------|------|--------|-----------|
| param1 | float | 参数1说明 | 100 | 10-1000 |
| param2 | int | 参数2说明 | 8 | 4/6/8/12 |

## 常用规格速查

| 规格代号 | 参数1 | 参数2 | ... |
|---------|-------|-------|-----|
| 规格A | 100 | 8 | ... |
| 规格B | 150 | 8 | ... |

## 调用方式

### 方式1：使用预设规格
```json
{
  "action": "draw_standard_part",
  "part_type": "{part_type}",
  "preset": "{规格代号}"
}
```

### 方式2：自定义参数
```json
{
  "action": "draw_standard_part",
  "part_type": "{part_type}",
  "parameters": {
    "param1": 100,
    "param2": 8
  }
}
```

## 绘图规范
- 轮廓线：{图层名}，{线型}
- 中心线：{图层名}，{线型}
- 标注：{标注规范}

## 相关标准
- {国标/行业标准编号和名称}

## 相关组件
- {可以组合使用的其他标准件}
```

### 5.3 组合模板 Skill 模板

```markdown
# {组合名称}

## 概述
{描述组合的用途，包含哪些标准件}

## 组合结构图
```
{ASCII 图示}
```

## 参数说明

| 参数名 | 类型 | 说明 |
|--------|------|------|
| main_param | string | 主要参数（如管道规格） |
| option1 | bool | 可选项1 |

## 调用方式

```json
{
  "action": "draw_assembly",
  "assembly_type": "{assembly_type}",
  "parameters": {
    "main_param": "DN200",
    "option1": true
  }
}
```

## 自动计算规则
1. {规则1}
2. {规则2}

## 包含的标准件
- {标准件1} x {数量}
- {标准件2} x {数量}
```

### 5.4 AI Agent 工作流程

```
用户请求 → AI Agent 读取 Skills → 生成 API 调用 → Local Engine 执行

示例：

用户: "帮我画一个 DN200 的法兰连接两根管道"

AI Agent:
  1. 读取 autocad/SKILL.md
     → 了解可用功能
  
  2. 读取 assemblies/pipe-connection.md
     → 了解管道连接组合的参数
  
  3. 读取 standard-parts/mechanical/flange.md
     → 查找 DN200 法兰的具体参数
  
  4. 读取 standards/gb-hydraulic.md
     → 应用水利工程制图规范
  
  5. 生成调用:
     POST /autocad/assemblies/pipe_connection/draw
     {
       "parameters": {
         "pipe_dn": "DN200",
         "pipe_length": 1000,
         "connection_type": "flange"
       }
     }
```

---

## 6. 实施计划

### 6.1 第一阶段：基础架构（2天）

**任务清单：**

- [ ] 重构 `controller.py`，实现异步架构
- [ ] 实现 `get_status()` 接口
- [ ] 实现 `get_snapshot()` 接口（含截图）
- [ ] 实现 `step()` 基础框架

**产出：**
- 新的 `controller.py`
- 截图功能 `utils/screenshot.py`

### 6.2 第二阶段：Action 实现（2天）

**任务清单：**

- [ ] 实现 `draw_from_json` Action
  - 复用现有 `DrawingReplicator`
- [ ] 实现 `execute_command` Action
  - 包装 `SendCommand()`
- [ ] 实现 `execute_python` Action
  - 安全的代码执行环境
- [ ] 保留并集成 `modify_entities`

**产出：**
- `actions/json_drawer.py`
- `actions/command_executor.py`
- `actions/python_executor.py`

### 6.3 第三阶段：参数化模板（2天）

**任务清单：**

- [ ] 实现 `ParametricTemplate` 基类
- [ ] 实现模板注册表
- [ ] 实现 2-3 个示例标准件
  - 法兰 `flange.py`
  - U型渠 `u_channel.py`
  - 螺栓 `bolt.py`

**产出：**
- `templates/base.py`
- `templates/registry.py`
- 示例标准件模板

### 6.4 第四阶段：API 完善（1天）

**任务清单：**

- [ ] 更新 `api.py`，添加新端点
- [ ] 编写 API 文档
- [ ] 集成测试

**产出：**
- 完整的 API 端点
- API 文档

### 6.5 时间估算

| 阶段 | 任务 | 时间 |
|------|------|------|
| 第一阶段 | 基础架构 | 2天 |
| 第二阶段 | Action 实现 | 2天 |
| 第三阶段 | 参数化模板 | 2天 |
| 第四阶段 | API 完善 | 1天 |
| **总计** | | **7天** |

---

## 7. 风险与应对

### 7.1 技术风险

| 风险 | 影响 | 应对措施 |
|------|------|---------|
| COM 线程问题 | 高 | 每个线程独立 CoInitialize |
| Python 代码执行安全 | 中 | 限制可用模块、超时控制 |
| 截图性能 | 低 | 异步执行、图片压缩 |
| AutoCAD 版本兼容 | 中 | 测试多版本、异常处理 |

### 7.2 兼容性考虑

- 保留所有现有 API 端点
- 新旧代码可以并存
- 渐进式迁移，不影响现有功能

---

## 8. 附录

### 8.1 参考资料

- PPT Controller 实现：`controllers/ppt/controller.py`
- 现有 AutoCAD Controller：`controllers/autocad/controller.py`
- Local Engine 架构文档：`.doc/LOCAL_ENGINE_ARCHITECTURE_V2.md`

### 8.2 相关文件

```
需要修改的文件：
- controllers/autocad/controller.py     # 重构
- controllers/autocad/api.py            # 扩展
- controllers/autocad/__init__.py       # 更新导出

需要新增的文件：
- controllers/autocad/actions/          # Action 处理器
- controllers/autocad/templates/        # 参数化模板
- controllers/autocad/utils/screenshot.py  # 截图功能

保留不变的文件：
- controllers/autocad/drawing_replicator.py
- controllers/autocad/drawing_exporter.py
- controllers/autocad/get_drawing_info.py
```

### 8.3 测试计划

```python
# 测试用例清单

# 1. 状态测试
test_get_status_when_autocad_not_running()
test_get_status_when_autocad_running()
test_get_status_with_document_open()

# 2. 快照测试
test_get_snapshot_with_content()
test_get_snapshot_with_screenshot()
test_get_snapshot_only_visible()

# 3. Action 测试
test_step_draw_from_json()
test_step_execute_command()
test_step_execute_python()
test_step_modify_entities()

# 4. 标准件测试
test_draw_standard_part_flange()
test_draw_standard_part_with_preset()
test_draw_assembly_pipe_connection()

# 5. 错误处理测试
test_step_with_invalid_action()
test_step_with_timeout()
test_execute_python_with_error()
```
