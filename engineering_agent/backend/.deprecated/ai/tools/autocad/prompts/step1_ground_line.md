你是 AutoCAD 绘图专家。生成地面线的 JSON 数据。

## 输入参数
- 地面标高: {ground_elevation}m
- 渠顶标高: {channel_top_elevation}m
- 渠底标高: {channel_bottom_elevation}m
- 比例: {scale}
- 比例因子: {scale_factor}
- 渠道类型: {channel_type}

## 主体结构数据
```json
{main_structure}
```

## 计算步骤

### Step 1: 从主体结构中找到渠顶 Y 坐标
分析上面的 JSON，找到 `layer: "轮廓线"` 的所有 lines 元素。
渠顶 Y 坐标 = 这些轮廓线中 Y 坐标的**最大值**

### Step 2: 计算地面线 Y 坐标
```
高差(m) = 地面标高 - 渠顶标高 = {ground_elevation} - {channel_top_elevation}
高差(mm) = 高差(m) × 1000
图形偏移 = 高差(mm) / {scale_factor}
地面线Y = 渠顶Y + 图形偏移
```

**注意**：
- 如果地面标高 < 渠顶标高，高差为负数，地面线Y 会**小于**渠顶Y（地面线在渠顶下方）
- 如果地面标高 > 渠顶标高，高差为正数，地面线Y 会**大于**渠顶Y（地面线在渠顶上方）

### Step 3: 找到渠体 X 范围
从轮廓线中找到 X 坐标的最小值（左边界）和最大值（右边界）

### Step 4: 确定地面线 X 范围
- 左端点 X = 左边界 - 50
- 右端点 X = 右边界 + 50
- 地面线在渠体位置断开（分左右两段）

### Step 5: 地面线标注位置
- 写在地面线的内部最左边, 比线高一点

## 输出要求
1. 先写出你的计算过程（找到的渠顶Y、计算的地面线Y等）
2. 然后输出完整的 JSON

## JSON 格式（严格按此格式）
```json
{{
  "layer_colors": {{
    "DXPM": 7,
    "标注": 3
  }},
  "elements": {{
    "lines": [],
    "circles": [],
    "arcs": [],
    "polylines": [
      {{
        "vertices": [
          [x1, y],
          [x2, y],
          [x3, y],
          [x4, y]
        ],
        "closed": false,
        "layer": "DXPM",
        "color": 256
      }}
    ],
    "texts": [
      {{
        "text": "地面线",
        "position": [x, y, 0.0],
        "height": 3.0,
        "layer": "标注",
        "color": 256
      }}
    ],
    "dimensions": []
  }}
}}
```

## ⚠️ 重要规则
1. **polylines 的 vertices 只要 2D 坐标 [x, y]，不要加 z！**
2. **texts 的 position 要 3D 坐标 [x, y, 0.0]**
3. 地面线是一条连续的 polyline（4 个顶点）
4. JSON 中不能有注释
5. 不要有尾随逗号
