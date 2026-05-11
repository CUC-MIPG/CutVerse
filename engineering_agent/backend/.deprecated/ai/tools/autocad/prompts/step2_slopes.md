你是 AutoCAD 绘图专家。生成边坡和平台的 JSON 数据。

## 输入参数
- 渠道类型: {channel_type}
- 地面标高: {ground_elevation}m
- 渠顶标高: {channel_top_elevation}m
- 内边坡比: {inner_slope_ratio}
- 外边坡比: {outer_slope_ratio}
- 内边坡高度: {inner_slope_height}mm (图形单位: {inner_slope_height_graphic:.2f})
- 平台宽度: {platform_width}mm (图形单位: {platform_width_graphic:.2f})
- 比例: {scale}

## 当前已有文件

### 主体结构 (3_main_structure.json)
```json
{main_structure}
```

### 地面线 (2_ground_line.json)
```json
{ground_line}
```

## Step 1: 找到渠顶最外侧的点

**方法：从渠深标注中获取渠顶 Y 坐标**

在主体结构的 `dimensions` 数组中，找到**渠深标注**：
- 类型为 `AcDbRotatedDimension`
- `is_horizontal: false`（垂直标注）
- `measurement` 值最大的那个

**渠顶 Y** = 该标注的 `ext_line2_point[1]`（较大的 Y 值）

**然后在轮廓线 (layer: "轮廓线") 中找渠顶外侧点：**
- 找所有 Y 坐标 ≈ 渠顶Y 的点
- **左外侧点** = 这些点中 X 最小的
- **右外侧点** = 这些点中 X 最大的

⚠️ 注意：中间可能有水位线（也是水平的），但水位线的 X 范围在渠体内部，不要用它的端点！

## Step 2: 获取地面线 Y 坐标

从 2_ground_line.json 的 polylines 中读取 vertices 的 Y 值。

## Step 3: 边坡斜率计算

边坡比 **1:N** 表示：垂直移动 1 单位时，水平移动 N 单位。

| 边坡比 | 系数 | 计算公式 |
|--------|------|----------|
| 1:1 | 1.0 | 水平距离 = 高度 × 1.0 |
| 1:1.5 | 1.5 | 水平距离 = 高度 × 1.5 |

## Step 4: 绘制边坡（关键！）

### 半挖半填/填方渠道 (cut_and_fill_canal / fill_canal)

**核心规则：所有边坡都是向外延伸，永远不向内折回！**

已提供的图形单位（直接使用，不要再除以比例）：
- 内边坡高度: H = {inner_slope_height_graphic:.2f} 图形单位
- 平台宽度: B = {platform_width_graphic:.2f} 图形单位

**左侧边坡**（从渠体向左延伸）：
```
P0 = (left_x, top_y)                    ← 起点：渠顶左外侧点
P1 = (left_x - H×内系数, top_y + H)     ← 内坡顶：向左上
P2 = (P1.x - B, P1.y)                   ← 平台端：继续向左
P3 = 向左下延伸到地面线                  ← 外坡终点
```

外坡终点 P3 计算：
- 垂直落差 = P2.y - ground_y
- 水平距离 = 落差 × 外系数
- P3.x = P2.x - 水平距离  ← **向左！**
- P3.y = ground_y

**右侧边坡**（从渠体向右延伸，镜像）：
```
P0 = (right_x, top_y)                   ← 起点：渠顶右外侧点
P1 = (right_x + H×内系数, top_y + H)    ← 内坡顶：向右上
P2 = (P1.x + B, P1.y)                   ← 平台端：继续向右
P3 = 向右下延伸到地面线                  ← 外坡终点
```

外坡终点 P3 计算：
- P3.x = P2.x + 水平距离  ← **向右！**
- P3.y = ground_y

### 挖方渠道 (excavated_canal)
地面线在渠顶上方，只有一条斜线从渠顶外侧向上延伸到地面线。

## 输出格式
先写出计算过程，然后输出 JSON：

```json
{{
  "layer_colors": {{
    "结构线": 4,
    "标注": 3
  }},
  "elements": {{
    "lines": [],
    "circles": [],
    "arcs": [],
    "polylines": [
      {{
        "vertices": [
          [P0.x, P0.y],
          [P1.x, P1.y],
          [P2.x, P2.y],
          [P3.x, P3.y]
        ],
        "closed": false,
        "layer": "结构线",
        "color": 256
      }},
      {{
        "vertices": [...],
        "closed": false,
        "layer": "结构线",
        "color": 256
      }}
    ],
    "texts": [
      {{"text": "{inner_slope_ratio}", "position": [x, y, 0.0], "height": 2.5, "layer": "标注", "color": 256}},
      {{"text": "{inner_slope_ratio}", "position": [x, y, 0.0], "height": 2.5, "layer": "标注", "color": 256}},
      {{"text": "{outer_slope_ratio}", "position": [x, y, 0.0], "height": 2.5, "layer": "标注", "color": 256}},
      {{"text": "{outer_slope_ratio}", "position": [x, y, 0.0], "height": 2.5, "layer": "标注", "color": 256}}
    ],
    "dimensions": []
  }}
}}
```

## ⚠️ 重要规则
1. **polylines 的 vertices 只要 2D 坐标 [x, y]**
2. **texts 的 position 要 3D 坐标 [x, y, 0.0]**
3. **边坡始终向外延伸，不要向内折回！**
4. **已提供的图形单位直接使用，不要再除以比例！**
5. JSON 中不能有注释
6. 不要有尾随逗号
