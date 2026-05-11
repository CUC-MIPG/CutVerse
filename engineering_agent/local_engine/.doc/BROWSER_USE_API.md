# Browser Use API（Local Engine）

本文件用于说明 **云端后端** 如何通过 **Local Engine** 的 HTTP 接口操控 `browser_use`（基于 `browser-use` 官方库，当前实现为 **CDP/真实浏览器** 方案）。

- **默认地址**: `http://127.0.0.1:8324`
- **Swagger**: `GET /docs`
- **路由前缀**: `/api/v1/browser_use`

> 备注：`browser_use` 虽然放在 `/api/v1/` 下，但 **不走** `POST /api/v1/execute` 的统一入口（目前是独立的 `/api/v1/browser_use/*` 路由）。

---

## 调用流程（后端视角）

### 方式 A：启动一个新浏览器并控制（connect）

- **(可选) 获取浏览器与 Profile**
  - `GET /api/v1/browser_use/installed_browsers`
  - `GET /api/v1/browser_use/profiles?browser_type=chrome|edge|auto`
- **启动并连接**
  - `POST /api/v1/browser_use/connect`
- **循环执行**
  - `POST /api/v1/browser_use/page_state` 获取元素列表（拿到 element `index`）
  - `POST /api/v1/browser_use/step` 按 element `index` 执行点击/输入等
- **结束**
  - `POST /api/v1/browser_use/disconnect`

> 注意：`/connect` 建议在用户关闭所有浏览器窗口时使用（避免 profile 被占用）。

### 方式 B：接管用户正在使用的浏览器（attach）

- **确保 Chrome/Edge 以 remote debugging 启动**
  - 方式 1：用户手工启动（示例）
    - Windows（示例路径仅供参考）:
      - `"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222`
  - 方式 2：让 Local Engine 帮用户创建/修改快捷方式（Windows）
    - `GET  /api/v1/browser_use/shortcuts/status`
    - `POST /api/v1/browser_use/shortcuts/enable_remote_debugging`（推荐 `mode=copy`，不改用户原快捷方式）
- **接管**
  - `POST /api/v1/browser_use/attach`
- **循环执行**
  - `POST /api/v1/browser_use/page_state`
  - `POST /api/v1/browser_use/step`
- **结束**
  - `POST /api/v1/browser_use/disconnect`

---

## 核心“操控消息”格式（后端需要发送什么）

后端在完成 `connect` 或 `attach` 后，主要通过 **`POST /api/v1/browser_use/step`** 来下发操作指令。

### POST `/api/v1/browser_use/step`

#### 请求体

```json
{
  "actions": [
    {
      "action": "go_to_url",
      "url": "https://example.com"
    }
  ]
}
```

- `actions`: `Array<object>`，按顺序执行；**遇到某一步失败会停止后续步骤**。
- 每个 action 至少包含字段 `action`（字符串，大小写不敏感，服务端会 `.lower()`）。

#### 响应体

```json
{
  "action_results": [
    { "success": true, "action": "go_to_url", "url": "https://example.com" }
  ],
  "page_state": {
    "url": "https://example.com",
    "title": "Example Domain",
    "screenshot_base64": "....",
    "elements": [
      {
        "index": 123,
        "tag": "a",
        "text": "More information...",
        "attributes": { "href": "https://www.iana.org/domains/example" },
        "position": { "x": 10, "y": 200, "width": 180, "height": 18 }
      }
    ],
    "element_count": 342
  }
}
```

- `action_results`: 每一步 action 的执行结果（数组）。
- `page_state`: **最终页面状态**（当前实现固定 `include_screenshot=true` 且 `max_elements=100`）。

> 如果你希望 **不带截图** / **自定义 max_elements**，请调用 `POST /api/v1/browser_use/page_state` 获取页面状态；`/step` 的 `page_state` 参数目前不可配置。

---

## 页面状态与元素索引

### POST `/api/v1/browser_use/page_state`

#### 请求体

```json
{
  "include_screenshot": true,
  "max_elements": 50
}
```

#### 响应体（字段说明）

- `url`: 当前 URL
- `title`: 当前标题
- `screenshot_base64`: 可选，Base64（当 `include_screenshot=true`）
- `elements`: 可交互元素列表（最多返回 `max_elements` 个）
  - `index`: **元素索引（selector_map 的 key）**，后续 `click_element/input_text` 需要传这个值
  - `tag`: HTML tag（如 `input` / `button` / `a`）
  - `text`: 元素文本/可读描述（截断到 100 字符）
  - `attributes`: DOM attributes（字典，原样透传，可能很大）
  - `position`: 可选，元素绝对位置 `{x,y,width,height}`（如果 browser-use 提供）
- `element_count`: selector_map 的总元素数（可能大于 `elements.length`）

> 重要：`elements[].index` **不保证是 0..N 的连续整数**，请以返回值为准，不要自行 re-index。

---

## Action 类型（`/api/v1/browser_use/step` 的 actions[]）

下面是当前实现支持的 action（以实际代码为准）。

### 导航类

- `go_to_url`
  - 请求: `{"action":"go_to_url","url":"https://..."}`
  - 响应: `{"success":true,"action":"go_to_url","url":"..."}`
- `go_back`
  - 请求: `{"action":"go_back"}`
- `go_forward`
  - 请求: `{"action":"go_forward"}`
- `refresh`
  - 请求: `{"action":"refresh"}`

### 元素交互

- `click_element`
  - 请求: `{"action":"click_element","index":123}`
  - 失败示例: `{"success":false,"error":"Element index 123 not found"}`
- `input_text`
  - 请求: `{"action":"input_text","index":123,"text":"hello"}`

> 提示：服务端在执行 `click_element/input_text` 前会内部刷新一次页面状态，以获得最新 selector_map；但后端仍应以最新 `page_state.elements` 为准选择 index。

### 滚动

- `scroll_down`
  - 请求: `{"action":"scroll_down","amount":500}`
- `scroll_up`
  - 请求: `{"action":"scroll_up","amount":500}`

### 键盘

- `press_key`
  - 请求: `{"action":"press_key","key":"Enter"}`
  - 说明：当前实现通过 CDP 发送按键，常用 `Enter/Tab/Escape/ArrowUp/ArrowDown/...`。

### 等待 / 截图 / 提取

- `wait`
  - 请求: `{"action":"wait","seconds":1}`
- `screenshot`
  - 请求: `{"action":"screenshot"}`
  - 响应字段: `image_base64`
- `extract_content`
  - 请求: `{"action":"extract_content","selector":"body"}`
  - 响应字段: `content`

### 窗口控制（Windows 常用）

- `maximize_window`
  - 请求: `{"action":"maximize_window"}`
- `minimize_window`
  - 请求: `{"action":"minimize_window"}`
- `set_window_size`
  - 请求: `{"action":"set_window_size","width":1280,"height":720}`

---

## 连接管理接口

### GET `/api/v1/browser_use/status`

返回当前控制器状态（是否已连接、使用的浏览器类型/Profile、当前 URL 等）。

### GET `/api/v1/browser_use/installed_browsers`

返回本机可用浏览器信息（chrome/edge 及其路径、user_data_dir）。

### GET `/api/v1/browser_use/profiles?browser_type=auto|chrome|edge`

返回浏览器 Profile 列表（directory/name/email）。

### POST `/api/v1/browser_use/connect`

启动新浏览器并连接。

请求体：

```json
{
  "browser_type": "auto",
  "profile_directory": "Default",
  "headless": false,
  "enable_default_extensions": false,
  "highlight_elements": true
}
```

成功响应（示例）：

```json
{
  "success": true,
  "message": "Connected via browser-use",
  "browser_type": "edge",
  "profile": "Default"
}
```

失败时通常为 HTTP 500（`detail` 为错误原因）。

### POST `/api/v1/browser_use/attach`

接管已开启 remote debugging 的浏览器。

请求体：

```json
{
  "cdp_url": "http://localhost:9222",
  "highlight_elements": true
}
```

### POST `/api/v1/browser_use/disconnect`

断开连接并关闭/停止会话。

---

## 快捷方式管理（Windows）

### GET `/api/v1/browser_use/shortcuts/status`

返回桌面/开始菜单/任务栏中 Chrome/Edge 快捷方式是否已包含 `--remote-debugging-port` 等信息。

### POST `/api/v1/browser_use/shortcuts/enable_remote_debugging`

请求体：

```json
{
  "port": 9222,
  "mode": "copy"
}
```

- `mode=copy`（推荐）：**不修改**用户原快捷方式，创建一个 `"(UseIt Debug)"` 后缀的新快捷方式用于调试接管。
- `mode=in_place`：就地修改用户原快捷方式参数（仍然不修改 profile / user-data-dir）。

### POST `/api/v1/browser_use/shortcuts/disable_remote_debugging`

默认行为：删除 `mode=copy` 创建的 UseIt Debug 快捷方式（不修改用户原快捷方式）。

---

## 错误与状态码约定（当前实现）

- `400 Not connected. Call /connect first.`：未连接就调用 `/page_state` 或 `/step`
- `500`：连接失败/接管失败/执行异常（FastAPI `HTTPException(detail=...)` 或捕获异常字符串）

