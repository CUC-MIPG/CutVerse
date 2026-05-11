# PowerPoint API 文档

## 概览

- 前缀: `/api/v1/ppt`
- 依赖: 本机已安装 Microsoft PowerPoint，通过 COM 直连
- 主要能力: 演示文稿管理、快照、结构化 Actions、代码执行、Skill 脚本

---

## 基础接口

| 接口 | 说明 |
|------|------|
| `GET /status` | 获取 PowerPoint 运行状态 |
| `POST /open` | 打开演示文稿 |
| `POST /close` | 关闭当前演示文稿 |
| `POST /snapshot` | 获取演示文稿快照 |
| `POST /step` | 统一执行入口（actions / code / skill 三选一） |

---

### GET /status

检查 PowerPoint 是否运行，以及当前是否有打开的演示文稿。

**返回示例:**
```json
{
  "success": true,
  "data": {
    "running": true,
    "has_presentation": true,
    "presentation_info": {
      "name": "demo.pptx",
      "path": "C:/Documents/demo.pptx",
      "saved": true,
      "slide_count": 10,
      "current_slide": 3
    }
  }
}
```

---

### POST /open

启动 PowerPoint 并打开指定演示文稿（如果 PowerPoint 未运行会自动启动）。

**请求:**
```json
{
  "file_path": "C:/Documents/demo.pptx",
  "read_only": false
}
```

**返回示例:**
```json
{
  "success": true,
  "data": {
    "presentation_info": {
      "name": "demo.pptx",
      "path": "C:/Documents/demo.pptx",
      "current_slide": 1,
      "slide_count": 10
    }
  }
}
```

---

### POST /close

关闭当前演示文稿。

**请求:**
```json
{
  "save": false
}
```

**返回示例:**
```json
{
  "success": true,
  "data": {
    "closed_presentation": "demo.pptx"
  }
}
```

---

## 快照接口

### POST /snapshot

获取当前演示文稿的内容结构和截图。

**请求参数:**

| 字段 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `include_content` | bool | true | 是否返回幻灯片内容 |
| `include_screenshot` | bool | true | 是否返回截图 base64 |
| `current_slide_only` | bool | false | 只返回当前幻灯片内容（推荐，减少 token） |
| `max_slides` | int | null | 限制返回的幻灯片数量 |
| `include_project_files` | bool | false | 是否附带项目文件树 |
| `project_path` | string | null | 项目根目录（`include_project_files=true` 时必填） |
| `project_max_depth` | int | 4 | 文件树最大深度 |

**请求示例:**
```json
{
  "include_content": true,
  "include_screenshot": true,
  "current_slide_only": true
}
```

**返回结构:**
```json
{
  "success": true,
  "data": {
    "presentation_info": {
      "name": "demo.pptx",
      "path": "C:/Documents/demo.pptx",
      "slide_count": 10,
      "current_slide": 3,
      "slide_width": 960,
      "slide_height": 540
    },
    "content": {
      "current_slide": {
        "slide_index": 3,
        "shape_count": 5,
        "shapes": [
          {
            "index": 1,
            "name": "header_bg",
            "type": "Rectangle",
            "left": 0, "top": 0, "width": 960, "height": 60,
            "fill_color": "#1E3A5F",
            "has_text": false
          },
          {
            "index": 2,
            "name": "title_text",
            "type": "TextBox",
            "left": 40, "top": 15, "width": 500, "height": 30,
            "has_text": true,
            "text": "演示文稿标题",
            "font_size": 24,
            "font_color": "#FFFFFF"
          },
          {
            "index": 3,
            "name": "data_table",
            "type": "Table",
            "left": 40, "top": 100, "width": 600, "height": 300,
            "table_markdown": "| 列1 | 列2 | 列3 |\n|-----|-----|-----|\n| A | B | C |"
          }
        ]
      }
    },
    "screenshot": "base64..."
  }
}
```

> `table_markdown` 字段仅在形状为表格时存在，内容为 Markdown 格式的表格数据。

---

## 核心执行接口

### POST /step

统一执行入口，**三种模式互斥，传其中一种即可**：

| 模式 | 触发条件 | 特点 |
|------|----------|------|
| **A: actions** | 传 `actions` 字段 | 进程内 COM 直调，快速安全，推荐首选 |
| **B: code** | 传 `code` 字段 | subprocess 执行，适合复杂脚本 |
| **C: skill** | 传 `skill_id` + `script_path` | 执行预置 Skill 脚本 |

**公共字段:**

| 字段 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `return_screenshot` | bool | true | 执行后是否返回截图 |
| `current_slide_only` | bool | true | 快照只返回当前幻灯片内容 |
| `timeout` | int | 120 | 超时秒数（code/skill 模式） |
| `language` | string | "PowerShell" | 代码语言：`PowerShell` 或 `Python` |
| `include_project_files` | bool | false | 是否附带项目文件树 |
| `project_path` | string | null | 项目根目录 |

**返回结构（所有模式）:**
```json
{
  "success": true,
  "data": {
    "execution": {
      "success": true,
      "results": [...],
      "error": null
    },
    "snapshot": {
      "presentation_info": {...},
      "content": {...},
      "screenshot": "base64..."
    }
  }
}
```

---

## Actions 详细说明（模式 A）

actions 是一个数组，按顺序执行，单个失败不中断后续执行。

```json
{
  "actions": [
    {"action": "add_slide", "layout": "blank"},
    {"action": "render_svg_layout", "slide": "current", "svg": "<svg .../>", "clear_slide": true}
  ],
  "return_screenshot": true,
  "current_slide_only": true
}
```

---

### 幻灯片管理

#### add_slide — 添加幻灯片

```json
{
  "action": "add_slide",
  "layout": "blank",
  "index": 3
}
```

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `layout` | string \| int | `"blank"` | 版式名称或 ppLayoutType 整数 |
| `index` | int | 末尾 | 插入位置（1-based） |

可用版式名称: `blank`, `title`, `title_content`, `two_content`, `title_only`, `centered_text`, `picture_with_caption`

**返回:** `{ "success": true, "slide_index": 4 }`

---

#### delete_slide — 删除幻灯片

```json
{
  "action": "delete_slide",
  "slide": 3
}
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `slide` | int | 幻灯片索引（1-based） |

---

#### duplicate_slide — 复制幻灯片

```json
{
  "action": "duplicate_slide",
  "slide": 2
}
```

**返回:** `{ "success": true, "new_slide_index": 3 }`

---

#### move_slide — 移动幻灯片

```json
{
  "action": "move_slide",
  "slide": 3,
  "to_index": 1
}
```

---

#### goto_slide — 跳转幻灯片

```json
{
  "action": "goto_slide",
  "slide": "next"
}
```

| `slide` 值 | 说明 |
|------------|------|
| `int` | 跳转到指定索引 |
| `"first"` | 第一页 |
| `"last"` | 最后一页 |
| `"next"` | 下一页 |
| `"prev"` | 上一页 |

---

### SVG 渲染

#### render_svg_layout — 渲染 SVG 布局

将 SVG 字符串转换为 PowerPoint 原生形状，是最核心的布局能力。

```json
{
  "action": "render_svg_layout",
  "slide": "current",
  "svg": "<svg viewBox='0 0 960 540' xmlns='http://www.w3.org/2000/svg'>...</svg>",
  "clear_slide": true
}
```

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `slide` | int \| `"current"` | `"current"` | 目标幻灯片 |
| `svg` | string | 必填 | SVG 字符串 |
| `clear_slide` | bool | false | 渲染前是否清空幻灯片所有形状 |

**支持的 SVG 元素:**

| 元素 | 说明 |
|------|------|
| `<rect>` | 矩形（支持 `rx`/`ry` 圆角） |
| `<ellipse>` / `<circle>` | 椭圆 / 圆 |
| `<text>` / `<tspan>` | 文本框（支持 `text-anchor`、`dominant-baseline`） |
| `<line>` | 直线 |
| `<path>` | 路径（直线、贝塞尔曲线、弧线，支持 `marker-end` 箭头） |
| `<image>` | 图片（需本地绝对路径） |
| `<g>` | 分组（支持 `transform: translate/scale/rotate/matrix`） |
| `<use>` | 引用 `<defs>` 中定义的模板元素 |
| `<defs>` + `<style>` | CSS 类样式定义 |

**handle_id 机制:**

SVG 元素上设置 `data-handle-id` 属性，渲染后该 shape 的 `Name` 属性会被设置为对应值，供后续 `update_element` / `delete_element` 精确定位：

```xml
<rect data-handle-id="header_bg" x="0" y="0" width="960" height="60" fill="#1E3A5F"/>
```

**SVG 编写建议:**
- `viewBox` 建议与幻灯片比例一致，如 `960x540`（16:9）或 `1200x660`
- 坐标单位为 SVG 用户单位，渲染时自动缩放到幻灯片尺寸（PPT 点）
- 颜色支持 `#RRGGBB`、`rgb(r,g,b)`、CSS 颜色名（如 `white`、`blue`）
- 箭头线：在 `<defs>` 中定义 `<marker id="arrow" ...>`，path 上加 `marker-end="url(#arrow)"`

---

### 原生对象插入

#### insert_native_chart — 插入图表

```json
{
  "action": "insert_native_chart",
  "slide": "current",
  "chart_type": "column_clustered",
  "bounding_box": {"x": 100, "y": 100, "w": 500, "h": 300},
  "data": [
    ["类别", "Q1", "Q2", "Q3"],
    ["产品A", 120, 150, 180],
    ["产品B", 90, 110, 140]
  ],
  "title": "季度销售对比",
  "handle_id": "sales_chart"
}
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `slide` | int \| `"current"` | 目标幻灯片 |
| `chart_type` | string | 图表类型（见下表） |
| `bounding_box` | object | 位置和尺寸（PPT 点单位） |
| `data` | array | 二维数组，第一行为列标题，第一列为行标题 |
| `title` | string | 图表标题（可选） |
| `style` | int | PowerPoint 图表样式编号（可选） |
| `handle_id` | string | 元素标识符（可选） |

常用图表类型: `column_clustered`（簇状柱形）, `column_stacked`（堆积柱形）, `bar_clustered`（簇状条形）, `line`（折线）, `line_markers`（带标记折线）, `pie`（饼图）, `area`（面积）, `scatter`（散点）

---

#### insert_native_table — 插入表格

```json
{
  "action": "insert_native_table",
  "slide": "current",
  "bounding_box": {"x": 50, "y": 100, "w": 600, "h": 250},
  "data": [
    ["姓名", "职位", "部门"],
    ["张三", "工程师", "研发"],
    ["李四", "设计师", "产品"]
  ],
  "first_row_header": true,
  "handle_id": "team_table"
}
```

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `slide` | int \| `"current"` | `"current"` | 目标幻灯片 |
| `bounding_box` | object | 必填 | 位置和尺寸 |
| `data` | array | 必填 | 二维数组 |
| `first_row_header` | bool | true | 第一行是否为表头（加粗样式） |
| `handle_id` | string | 可选 | 元素标识符 |

---

#### insert_media — 插入图片/媒体

```json
{
  "action": "insert_media",
  "slide": "current",
  "media_path": "C:/Images/logo.png",
  "bounding_box": {"x": 800, "y": 20, "w": 120, "h": 40},
  "handle_id": "logo"
}
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `media_path` | string | 媒体文件绝对路径 |
| `bounding_box` | object | 位置和尺寸 |
| `handle_id` | string | 元素标识符（可选） |

---

### 元素编辑

#### update_element — 修改元素属性

通过 `handle_id` 精确定位并修改 shape 属性。

```json
{
  "action": "update_element",
  "slide": "current",
  "handle_id": "header_bg",
  "properties": {
    "fill_color": "#2E5090",
    "width": 960,
    "height": 80
  }
}
```

| 属性 | 类型 | 说明 |
|------|------|------|
| `x` | float | 左边距（PPT 点） |
| `y` | float | 上边距（PPT 点） |
| `width` | float | 宽度 |
| `height` | float | 高度 |
| `rotation` | float | 旋转角度（度） |
| `visible` | bool | 是否可见 |
| `fill_color` | string | 填充色（`#RRGGBB` 或 `"none"`） |
| `line_color` | string | 边框色（`#RRGGBB` 或 `"none"`） |
| `line_weight` | float | 边框粗细（pt） |
| `text` | string | 文本内容（覆盖全部文本） |
| `font_name` | string | 字体名称 |
| `font_size` | float | 字号（pt） |
| `font_bold` | bool | 粗体 |
| `font_italic` | bool | 斜体 |
| `font_color` | string | 字体颜色 |
| `text_align` | string | 对齐：`left`、`center`、`right`、`justify` |

---

#### delete_element — 删除元素

```json
{
  "action": "delete_element",
  "slide": "current",
  "handle_id": "old_shape"
}
```

---

## 代码执行（模式 B）

直接执行 PowerShell 或 Python 脚本，通过 subprocess 运行，适合需要复杂逻辑的场景。

**PowerShell 示例:**
```json
{
  "code": "$ppt = New-Object -ComObject PowerPoint.Application\n$pres = $ppt.ActivePresentation\n$slide = $pres.Slides(1)\n$shape = $slide.Shapes.AddShape(1, 100, 100, 200, 100)\n$shape.TextFrame.TextRange.Text = 'Hello World'",
  "language": "PowerShell",
  "timeout": 60,
  "return_screenshot": true
}
```

**Python 示例:**
```json
{
  "code": "import win32com.client\nppt = win32com.client.GetActiveObject('PowerPoint.Application')\npres = ppt.ActivePresentation\nslide = pres.Slides(1)\nshape = slide.Shapes.AddShape(1, 100, 100, 200, 100)\nshape.Fill.ForeColor.RGB = 0xFF0000",
  "language": "Python",
  "timeout": 60
}
```

---

## Skill 脚本（模式 C）

执行预置在 SKILLS 目录下的脚本文件，参数通过 `parameters` 传入。

```json
{
  "skill_id": "ppt-create-org-chart",
  "script_path": "scripts/create_org_chart.ps1",
  "parameters": {
    "SlideIndex": 1,
    "ChartData": "CEO,CTO,CFO"
  },
  "language": "PowerShell",
  "timeout": 120
}
```

---

## 坐标系说明

PowerPoint 使用**点（pt）**为单位，1pt = 1/72 英寸。

标准 16:9 幻灯片尺寸为 **960 × 540 pt**（也可以是 720×540，取决于模板）。

`bounding_box` 和 SVG 坐标均使用此单位，SVG 的 `viewBox` 会自动缩放映射到实际幻灯片尺寸。

| 典型幻灯片尺寸 | 宽 (pt) | 高 (pt) |
|--------------|---------|---------|
| 16:9 宽屏 | 960 | 540 |
| 4:3 标准 | 720 | 540 |
| A4 竖版 | 538 | 760 |

---

## 错误响应

```json
{
  "success": false,
  "error": "Shape not found: 'header_bg' on slide 3",
  "data": {
    "execution": {
      "success": false,
      "results": [...],
      "error": "Action #1 (update_element): Shape not found: 'header_bg'"
    },
    "snapshot": {...}
  }
}
```

> 在 actions 模式下，单个 action 失败不会中断后续 actions 的执行。
