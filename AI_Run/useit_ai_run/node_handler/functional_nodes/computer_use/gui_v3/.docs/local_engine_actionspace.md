Local engine要求的action 格式：
---

## 鼠标

### `left_click` / `right_click` / `middle_click`
- params：
  - `x?: int`
  - `y?: int`
- 返回：`{ "success": true }`

### `double_click`
- params：
  - `x?: int`
  - `y?: int`
  - `button?: "left" | "right" | "middle"`（默认 `left`）

### `mouse_move` / `move_cursor`
- params：
  - `x: int`
  - `y: int`
- 返回：
  - 成功：`{ "success": true }`
  - 缺参：`{ "success": false, "error": "x and y required" }`

### `mouse_down` / `mouse_up`
- params：
  - `button?: "left" | "right" | "middle"`（默认 `left`）
  - `x?: int`
  - `y?: int`

### `drag`
- params（支持两种）：
  1. 折线路径：
     - `path: [[x1,y1],[x2,y2],...]`
     - `button?: string`
     - `speed?: number`（像素/秒）
  2. 起止/偏移：
     - `start_x?: int`（兼容 `x`）
     - `start_y?: int`（兼容 `y`）
     - `end_x?: int`
     - `end_y?: int`
     - `dx?: int`（兼容 `offset_x`）
     - `dy?: int`（兼容 `offset_y`）
- 返回（成功）：
  - `success`
  - `path_points`
  - `total_length`
  - `duration`

### `drag_to`
- params：
  - `x: int`
  - `y: int`

### `scroll`
- params：
  - `dx?: int`（兼容 `scroll_x`，默认 0）
  - `dy?: int`（兼容 `scroll_y`，默认 0）
  - `x?: int`
  - `y?: int`

### `scroll_down` / `scroll_up`
- params：
  - `clicks?: int`（默认 `3`）

### `get_cursor_position`
- params：无
- 返回：

```json
{
  "success": true,
  "position": {
    "x": 100,
    "y": 200
  }
}
```

---

## 键盘

### `type` / `type_text`
- params：
  - `text: string`
- 说明：
  - 内部通过剪贴板 + `Ctrl+V` 粘贴，支持中文/Unicode

### `key` / `press_key`
- params：
  - `key: string`

### `key_down` / `key_up`
- params：
  - `key: string`

### `hotkey` / `key_combination`
- params（两种格式都支持）：
  - `keys: "ctrl+c"` 或 `["ctrl","c"]`
  - 兼容字段：`combination`

