# AutoCAD V2 API 精简文档

## 概览
- 前缀: `/api/v1/autocad/v2`
- 主要能力: 状态、图纸管理、快照、执行动作、标准件
- 执行动作统一走 `POST /step`

## 基础接口

| 接口 | 说明 |
|------|------|
| `GET /status` | 获取 AutoCAD 运行状态与当前文档信息 |
| `POST /open` | 打开图纸: `{ "file_path": "C:\\path\\file.dwg", "read_only": false }` |
| `POST /close` | 关闭当前图纸: `{ "save": false }` |
| `POST /new` | 新建图纸: `{ "template": "C:\\path\\template.dwt" }` (可选) |
| `POST /activate` | 切换活动图纸: `{ "name": "Drawing1.dwg" }` 或 `{ "index": 0 }` |

## 快照接口

**GET/POST `/snapshot`**

参数:
- `include_content`: 是否包含图纸内容 (默认 true)
- `include_screenshot`: 是否包含截图 base64 (默认 true)
- `only_visible`: 是否只提取可见区域 (默认 false)
- `max_entities`: 最大实体数量 (默认 null，不限制)

返回结构:
```json
{
  "document_info": {
    "name": "Drawing1.dwg",
    "path": "C:\\...",
    "bounds": {"min": [x, y], "max": [x, y]}
  },
  "content": {
    "layer_colors": {"图层名": 颜色值},
    "elements": {
      "lines": [...],
      "circles": [...],
      "arcs": [...],
      "polylines": [...],
      "texts": [...],
      "dimensions": [...]
    },
    "summary": {"lines": 10, "circles": 2, ...}
  },
  "screenshot": "base64..."
}
```

## 核心动作接口 `POST /step`

公共字段:
- `action`: `"draw_from_json"` | `"execute_python_com"`
- `timeout`: 超时秒数 (默认 60)
- `return_screenshot`: 是否返回截图 (默认 true)

### draw_from_json

绘制 JSON 结构化数据，支持的元素类型:
- `lines`: 直线 `{ "start": [x,y,z], "end": [x,y,z], "layer": "...", "color": 256 }`
- `circles`: 圆 `{ "center": [x,y,z], "radius": r }`
- `arcs`: 圆弧 `{ "center": [x,y,z], "radius": r, "start_angle": deg, "end_angle": deg }`
- `polylines`: 多段线 `{ "vertices": [[x,y], ...], "closed": false }`
- `texts`: 文字 `{ "text": "内容", "position": [x,y,z], "height": 2.5 }`
- `dimensions`: 标注 (支持 Aligned, Rotated, Radial, Angular 等)

```json
{
  "action": "draw_from_json",
  "data": {
    "layer_colors": {"轮廓": 7, "标注": 3},
    "elements": {
      "lines": [{"start": [0,0,0], "end": [100,0,0], "layer": "轮廓"}],
      "texts": [{"text": "示例", "position": [50,10,0], "height": 5}]
    }
  }
}
```

### execute_python_com

执行 Python COM 代码，预置变量:
- `acad`: AutoCAD Application 对象
- `doc`: 当前 Document 对象
- `ms`: ModelSpace 对象
- `vtPoint(x,y,z)`: 创建 COM 点坐标的辅助函数

```json
{
  "action": "execute_python_com",
  "code": "line = ms.AddLine(vtPoint(0,0,0), vtPoint(100,100,0))\nline.Color = 1"
}
```

> **执行 AutoCAD 命令**: `doc.SendCommand("ZOOM E\n")` (命令末尾需要 `\n`)

## 标准件接口

| 接口 | 说明 |
|------|------|
| `GET /standard_parts` | 列出所有可用标准件及其参数/预设 |
| `GET /standard_parts/{type}/presets` | 获取某类标准件的预设规格 |
| `POST /standard_parts/{type}/draw` | 绘制标准件 |

绘制请求:
```json
{
  "preset": "DN100",
  "parameters": {},
  "position": [0, 0]
}
```

## 兼容旧接口
- `POST /execute_drawing` → 内部转为 `step(draw_from_json)`
- `GET /visible_drawing_data` → 内部转为 `snapshot(only_visible=true)`
