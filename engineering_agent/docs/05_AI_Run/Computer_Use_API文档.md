# Computer Use API 文档

## 概述

Computer Use API 提供了一套完整的本地计算机控制接口，支持鼠标、键盘、屏幕截图等操作。本文档详细说明了所有支持的 action 类型及其调用方式。

## API 端点

### 执行计算机操作

**端点**: `POST /execute_computer_use`

**请求格式**:
```json
{
  "actions": [
    {
      "type": "action_type",
      // ... 其他参数
    }
  ]
}
```

**响应格式**:
```json
{
  "status": "ok",
  "results": [
    {
      "index": 0,
      "ok": true,
      "result": {
        "type": "action_type",
        // ... 执行结果
      }
    }
  ]
}
```

### 获取屏幕信息

**端点**: `GET /screen_info`

**响应格式**:
```json
{
  "width": 1920,
  "height": 1080,
  "source": "computer_interface"
}
```

---

## 支持的 Action 类型

### 1. click - 鼠标点击

在指定坐标位置执行鼠标点击操作。

**参数**:
- `type`: `"click"` (必需)
- `button`: 鼠标按键类型 (可选，默认: `"left"`)
  - 可选值: `"left"`, `"right"`, `"wheel"`, `"back"`, `"forward"`
- `x`: 点击的 X 坐标 (必需)
- `y`: 点击的 Y 坐标 (必需)

**示例**:
```json
{
  "type": "click",
  "button": "left",
  "x": 100,
  "y": 200
}
```

**实现位置**: `computer_use_controller.py:175-190`

---

### 2. double_click - 双击

在指定坐标位置执行鼠标双击操作。

**参数**:
- `type`: `"double_click"` (必需)
- `button`: 鼠标按键类型 (可选，默认: `"left"`)
  - 可选值: `"left"`, `"right"`, `"wheel"`, `"back"`, `"forward"`
- `x`: 双击的 X 坐标 (可选，默认: `0`)
- `y`: 双击的 Y 坐标 (可选，默认: `0`)

**示例**:
```json
{
  "type": "double_click",
  "button": "left",
  "x": 150,
  "y": 250
}
```

**注意**: action type 必须使用小写和下划线格式 `"double_click"`，而不是 `"DOUBLE_CLICK"`

**实现位置**: `computer_use_controller.py:192-199`

---

### 3. drag - 拖拽

按住鼠标按键并沿指定路径拖拽。

**参数**:
- `type`: `"drag"` (必需)
- `button`: 鼠标按键类型 (可选，默认: `"left"`)
  - 可选值: `"left"`, `"right"`, `"wheel"`, `"back"`, `"forward"`
- `path`: 拖拽路径，由坐标点组成的列表 (可选)
  - 格式: `[[x1, y1], [x2, y2], ...]`

**示例**:
```json
{
  "type": "drag",
  "button": "left",
  "path": [
    [100, 100],
    [200, 150],
    [300, 200]
  ]
}
```

**实现逻辑**:
1. 在起始点 (path[0]) 按下鼠标
2. 依次移动到后续各点
3. 在最后一点释放鼠标

**实现位置**: `computer_use_controller.py:201-220`

---

### 4. keypress - 按键

执行键盘按键操作，支持组合键。

**参数**:
- `type`: `"keypress"` (必需)
- `keys`: 按键列表 (必需)
  - 格式: `["key1", "key2", ...]`
  - 示例: `["ctrl", "a"]` 表示 Ctrl+A

**示例**:
```json
{
  "type": "keypress",
  "keys": ["ctrl", "c"]
}
```

**组合键示例**:
```json
{
  "type": "keypress",
  "keys": ["ctrl", "shift", "esc"]
}
```

**单个按键示例**:
```json
{
  "type": "keypress",
  "keys": ["enter"]
}
```

**实现位置**: `computer_use_controller.py:222-228`

---

### 5. move - 移动鼠标

将鼠标光标移动到指定坐标位置。

**参数**:
- `type`: `"move"` (必需)
- `x`: 目标 X 坐标 (必需)
- `y`: 目标 Y 坐标 (必需)

**示例**:
```json
{
  "type": "move",
  "x": 500,
  "y": 300
}
```

**实现位置**: `computer_use_controller.py:230-235`

---

### 6. screenshot - 截图

捕获当前屏幕截图。

**参数**:
- `type`: `"screenshot"` (必需)

**示例**:
```json
{
  "type": "screenshot"
}
```

**返回结果**:
```json
{
  "type": "screenshot",
  "image_base64": "iVBORw0KGgoAAAANSUhEUgAA..."
}
```

**特性**:
- 截图会自动缩放，长边最大为 1920 像素
- 返回 Base64 编码的 PNG 格式图像
- 使用高质量 LANCZOS 算法缩放

**实现位置**: `computer_use_controller.py:237-246`

---

### 7. scroll - 滚动

在指定位置执行滚动操作。

**参数**:
- `type`: `"scroll"` (必需)
- `scroll_x`: 水平滚动量 (必需)
- `scroll_y`: 垂直滚动量 (必需)
- `x`: 滚动位置的 X 坐标 (必需)
- `y`: 滚动位置的 Y 坐标 (必需)

**示例** - 向下滚动:
```json
{
  "type": "scroll",
  "scroll_x": 0,
  "scroll_y": -100,
  "x": 500,
  "y": 500
}
```

**示例** - 向上滚动:
```json
{
  "type": "scroll",
  "scroll_x": 0,
  "scroll_y": 100,
  "x": 500,
  "y": 500
}
```

**注意**: scroll_x 和 scroll_y 是相对滚动量，正值和负值表示不同方向

**实现位置**: `computer_use_controller.py:248-257`

---

### 8. type - 输入文本

在当前焦点位置输入文本。

**参数**:
- `type`: `"type"` (必需)
- `text`: 要输入的文本内容 (必需)

**示例**:
```json
{
  "type": "type",
  "text": "Hello, World!"
}
```

**中文输入示例**:
```json
{
  "type": "type",
  "text": "你好，世界！"
}
```

**实现位置**: `computer_use_controller.py:259-263`

---

### 9. wait - 等待

暂停执行指定时间。

**参数**:
- `type`: `"wait"` (必需)
- `seconds`: 等待时长（秒） (可选，默认: `1.0`)
  - 支持浮点数

**示例** - 等待 1 秒:
```json
{
  "type": "wait",
  "seconds": 1
}
```

**示例** - 等待 0.5 秒:
```json
{
  "type": "wait",
  "seconds": 0.5
}
```

**实现位置**: `computer_use_controller.py:265-269`

---

## 完整调用示例

### Python 调用示例

```python
import requests
import json

# API 端点
url = "http://127.0.0.1:8080/execute_computer_use"

# 构造动作序列
actions = [
    {
        "type": "move",
        "x": 100,
        "y": 100
    },
    {
        "type": "click",
        "button": "left",
        "x": 100,
        "y": 100
    },
    {
        "type": "type",
        "text": "Hello World"
    },
    {
        "type": "keypress",
        "keys": ["enter"]
    }
]

# 发送请求
response = requests.post(url, json={"actions": actions})
result = response.json()

# 处理结果
if result["status"] == "ok":
    for item in result["results"]:
        if item["ok"]:
            print(f"Action {item['index']} succeeded: {item['result']}")
        else:
            print(f"Action {item['index']} failed: {item['error']}")
```

### JavaScript 调用示例

```javascript
const url = "http://127.0.0.1:8080/execute_computer_use";

const actions = [
    {
        type: "screenshot"
    },
    {
        type: "move",
        x: 200,
        y: 200
    },
    {
        type: "double_click",
        button: "left",
        x: 200,
        y: 200
    }
];

fetch(url, {
    method: "POST",
    headers: {
        "Content-Type": "application/json"
    },
    body: JSON.stringify({ actions })
})
.then(response => response.json())
.then(result => {
    if (result.status === "ok") {
        result.results.forEach(item => {
            if (item.ok) {
                console.log(`Action ${item.index} succeeded:`, item.result);
                // 如果是截图，可以获取 base64 图像
                if (item.result.type === "screenshot") {
                    const imageBase64 = item.result.image_base64;
                    console.log("Screenshot captured, length:", imageBase64.length);
                }
            } else {
                console.error(`Action ${item.index} failed:`, item.error);
            }
        });
    }
})
.catch(error => console.error("Request failed:", error));
```

### cURL 调用示例

```bash
curl -X POST http://127.0.0.1:8080/execute_computer_use \
  -H "Content-Type: application/json" \
  -d '{
    "actions": [
      {
        "type": "move",
        "x": 300,
        "y": 300
      },
      {
        "type": "click",
        "button": "left",
        "x": 300,
        "y": 300
      }
    ]
  }'
```

---

## 错误处理

### 常见错误

1. **不支持的 action 类型**
   - 错误: `ValueError: Unsupported action type: DOUBLE_CLICK`
   - 原因: action type 使用了错误的格式（大写）
   - 解决: 使用小写加下划线格式，如 `"double_click"` 而不是 `"DOUBLE_CLICK"`

2. **缺少必需参数**
   - 错误: KeyError
   - 原因: action 缺少必需的参数
   - 解决: 检查并补充所有必需参数

3. **连接失败**
   - 错误: Computer connection FAILED
   - 原因: Computer Server 未运行或端口被占用
   - 解决: 确保 Computer Server 在 8080 端口运行

### 错误响应格式

```json
{
  "status": "error",
  "results": [],
  "message": "错误详细信息"
}
```

或单个 action 失败:

```json
{
  "status": "ok",
  "results": [
    {
      "index": 0,
      "ok": false,
      "error": "错误描述"
    }
  ]
}
```

---

## 技术细节

### 坐标系统
- 所有坐标均为屏幕绝对坐标
- 原点 (0, 0) 位于屏幕左上角
- X 轴向右递增，Y 轴向下递增

### 截图缩放
- 自动将截图长边缩放至最大 1920 像素
- 短边按比例缩放
- 使用 LANCZOS 高质量算法
- 输出格式: PNG

### 端口配置
- 默认端口: `8080`
- 可通过 `TARGET_PORT` 常量配置

### 连接管理
- 每次请求创建新的 Computer 连接
- 使用 async context manager 自动管理资源
- 避免长生命周期连接占用

---

## 源码位置

- 主控制器: `engineering_agent/local_engine/controllers/computer_use/computer_use_controller.py`
- API 路由: `engineering_agent/local_engine/controllers/computer_use/api.py`
- Action 类型定义: `computer_use_controller.py:93-157`

---

## 版本信息

- 文档生成日期: 2025-12-22
- 基于代码版本: computer_use_controller.py
- API 版本: v1

---

## 附录：所有 Action 类型快速参考

| Action Type | 必需参数 | 可选参数 | 说明 |
|------------|---------|---------|------|
| click | type, x, y | button | 鼠标点击 |
| double_click | type | button, x, y | 鼠标双击 |
| drag | type | button, path | 鼠标拖拽 |
| keypress | type, keys | - | 键盘按键 |
| move | type, x, y | - | 移动鼠标 |
| screenshot | type | - | 屏幕截图 |
| scroll | type, scroll_x, scroll_y, x, y | - | 滚动操作 |
| type | type, text | - | 输入文本 |
| wait | type | seconds | 等待暂停 |
