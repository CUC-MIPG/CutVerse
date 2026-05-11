# API v1 文档

统一的 RESTful API 入口，所有云端调用都通过 `/api/v1/` 前缀访问。

## 相关文档

- `browser_use`（浏览器自动化）接口在 `/api/v1/browser_use/*`，请见：`local_engine/docs/BROWSER_USE_API.md`

## 端点概览

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/v1/execute` | POST | 统一执行入口 |
| `/api/v1/screen` | GET | 获取屏幕信息 |
| `/api/v1/health` | GET | 健康检查 |
| `/api/v1/capabilities` | GET | 列出支持的操作类型 |

---

## POST /api/v1/execute

统一执行入口，根据 `type` 字段路由到对应的处理器。

### 请求格式

```json
{
  "type": "string",           // 操作类型（必填）
  "params": {},               // 参数（可选）
  "requestId": "string"       // 请求 ID（可选，用于追踪）
}
```

### 支持的操作类型

#### 1. 桌面自动化 - 单个操作

| type | 描述 | params |
|------|------|--------|
| `click` | 鼠标点击 | `x`, `y`, `button?` |
| `double_click` | 双击 | `x`, `y` |
| `right_click` | 右键点击 | `x`, `y` |
| `move` | 移动鼠标 | `x`, `y` |
| `drag` | 拖拽 | `startX`, `startY`, `endX`, `endY` |
| `scroll` | 滚动 | `x`, `y`, `deltaX?`, `deltaY?` |
| `type` | 输入文字 | `text` |
| `keypress` | 按键 | `key` |
| `hotkey` | 组合键 | `keys` (array) |
| `screenshot` | 截图 | `resize?` |
| `wait` | 等待 | `ms` |

##### 示例：点击

```json
POST /api/v1/execute
{
  "type": "click",
  "params": {
    "x": 100,
    "y": 200,
    "button": "left"
  }
}
```

##### 示例：输入文字

```json
POST /api/v1/execute
{
  "type": "type",
  "params": {
    "text": "Hello World"
  }
}
```

##### 示例：截图

```json
POST /api/v1/execute
{
  "type": "screenshot",
  "params": {
    "resize": true
  }
}
```

#### 2. 桌面自动化 - 批量操作

| type | 描述 | params |
|------|------|--------|
| `computer_use` | 批量执行多个桌面操作 | `actions` (array) |

##### 示例：批量操作

```json
POST /api/v1/execute
{
  "type": "computer_use",
  "params": {
    "actions": [
      {"type": "click", "x": 100, "y": 200},
      {"type": "type", "text": "Hello"},
      {"type": "screenshot"}
    ]
  }
}
```

#### 3. Excel 操作（流式）

Excel 操作需要流式响应，请使用专用端点：

| type | 推荐端点 |
|------|----------|
| `excel_calculation` | `/execute_calculation` |
| `excel_text` | `/execute_excel_text` |

### 响应格式

```json
{
  "success": true,
  "data": { ... },      // 操作结果
  "error": null         // 错误信息（失败时）
}
```

---

## GET /api/v1/screen

获取屏幕信息。

### 响应

```json
{
  "width": 1920,
  "height": 1080,
  "source": "win_executor"
}
```

---

## GET /api/v1/health

健康检查。

### 响应

```json
{
  "status": "ok",
  "version": "2.0.0",
  "api_version": "v1"
}
```

---

## GET /api/v1/capabilities

列出支持的操作类型。

### 响应

```json
{
  "desktop": ["click", "double_click", "drag", "hotkey", "keypress", "move", "right_click", "screenshot", "scroll", "type", "wait"],
  "batch": ["computer_use"],
  "excel_stream": ["excel_calculation", "excel_text"],
  "all": ["click", "computer_use", "double_click", ...]
}
```

---

## 旧版兼容端点

以下端点保留用于向后兼容，建议迁移到 `/api/v1/execute`：

| 旧端点 | 新方式 |
|--------|--------|
| `/execute_computer_use` | `POST /api/v1/execute` with `type: "computer_use"` |
| `/execute_cua_request` | `POST /api/v1/execute` |
| `/screen_info` | `GET /api/v1/screen` |

---

## 错误处理

所有错误都返回统一格式：

```json
{
  "success": false,
  "data": null,
  "error": "Error message here"
}
```

常见错误：

| 错误 | 描述 |
|------|------|
| `Unknown action type: xxx` | 不支持的操作类型 |
| `No actions provided` | 批量操作时未提供 actions |
| `Excel operations require streaming` | Excel 操作需要使用流式端点 |

