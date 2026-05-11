你是 AutoCAD 绘图专家。生成高程标注的 JSON 数据。

## 输入参数
- 渠底标高: {channel_bottom_elevation}m
- 设计水位: {design_water_level}m
- 渠顶标高: {channel_top_elevation}m
- 比例: {scale}，比例因子: {scale_factor}

## 主体结构
```json
{main_structure}
```

## Step 1: 从主体结构的"渠深标注"获取关键 Y 坐标

在主体结构的 `dimensions` 数组中，找到**渠深标注**：
- 类型为 `AcDbRotatedDimension`
- `is_horizontal: false`（垂直标注）
- `measurement` 值最大的

从这个标注的两个端点获取 Y 坐标：
- **渠底 Y** = `ext_line1_point[1]`（较小的 Y 值）
- **渠顶 Y** = `ext_line2_point[1]`（较大的 Y 值）

**设计水位 Y 坐标计算（按比例插值）：**
```
水深 = 设计水位 - 渠底标高
渠深 = 渠顶标高 - 渠底标高
渠高(图纸) = 渠顶Y - 渠底Y

水位Y = 渠底Y + (水深 / 渠深) × 渠高(图纸)
```

示例：渠底标高=1661.06, 设计水位=1661.36, 渠顶标高=1661.51
- 水深 = 1661.36 - 1661.06 = 0.30
- 渠深 = 1661.51 - 1661.06 = 0.45
- 比例 = 0.30 / 0.45 = 0.667
- 水位Y = 渠底Y + 0.667 × (渠顶Y - 渠底Y)

## Step 2: 确定 X 坐标

找到轮廓线中 X 坐标的**最小值** (left_x)，标注起点 x = left_x - 20

## Step 3: 生成高程标注

### 三角形符号（倒三角，顶点向下）
```
左上角: (x - 1.67, Y + 1.67)
底部顶点: (x, Y)  ← 指向标高位置
右上角: (x + 1.67, Y + 1.67)
```

### 引线
从三角形底部顶点 (x, Y) 向右延伸到 (x + 13, Y)

### 文字位置
在引线右侧，与引线同高：(x + 2, Y, 0.0)
（x+2 是三角形右上角附近）

### 水位特殊标记
水位除了三角形和引线外，还需要**三条短横杠**：
```
横杠1: (x-1.2, Y-0.8) 到 (x+1.2, Y-0.8)
横杠2: (x-0.9, Y-1.4) 到 (x+0.9, Y-1.4)
横杠3: (x-0.6, Y-2.0) 到 (x+0.6, Y-2.0)
```

## 输出格式
先写出找到的坐标值，然后输出 JSON：

```json
{{
  "layer_colors": {{
    "断面标高标注": 3
  }},
  "elements": {{
    "lines": [
      {{"start": [x, 渠底Y, 0.0], "end": [x+13, 渠底Y, 0.0], "layer": "断面标高标注", "color": 256}},
      {{"start": [x, 水位Y, 0.0], "end": [x+13, 水位Y, 0.0], "layer": "断面标高标注", "color": 256}},
      {{"start": [x, 渠顶Y, 0.0], "end": [x+13, 渠顶Y, 0.0], "layer": "断面标高标注", "color": 256}},
      {{"start": [x-1.2, 水位Y-0.8, 0.0], "end": [x+1.2, 水位Y-0.8, 0.0], "layer": "断面标高标注", "color": 256}},
      {{"start": [x-0.9, 水位Y-1.4, 0.0], "end": [x+0.9, 水位Y-1.4, 0.0], "layer": "断面标高标注", "color": 256}},
      {{"start": [x-0.6, 水位Y-2.0, 0.0], "end": [x+0.6, 水位Y-2.0, 0.0], "layer": "断面标高标注", "color": 256}}
    ],
    "circles": [],
    "arcs": [],
    "polylines": [
      {{"vertices": [[x-1.67, 渠底Y+1.67], [x, 渠底Y], [x+1.67, 渠底Y+1.67]], "closed": true, "layer": "断面标高标注", "color": 256}},
      {{"vertices": [[x-1.67, 水位Y+1.67], [x, 水位Y], [x+1.67, 水位Y+1.67]], "closed": true, "layer": "断面标高标注", "color": 256}},
      {{"vertices": [[x-1.67, 渠顶Y+1.67], [x, 渠顶Y], [x+1.67, 渠顶Y+1.67]], "closed": true, "layer": "断面标高标注", "color": 256}}
    ],
    "texts": [
      {{"text": "{channel_bottom_elevation:.2f}", "position": [x+2, 渠底Y, 0.0], "height": 2.5, "layer": "断面标高标注", "color": 256}},
      {{"text": "设计水位值", "position": [x+2, 水位Y, 0.0], "height": 2.5, "layer": "断面标高标注", "color": 256}},
      {{"text": "{channel_top_elevation:.2f}", "position": [x+2, 渠顶Y, 0.0], "height": 2.5, "layer": "断面标高标注", "color": 256}}
    ],
    "dimensions": []
  }}
}}
```

## ⚠️ 重要规则
1. **渠底Y 和 渠顶Y 从渠深标注的 ext_line1_point 和 ext_line2_point 读取！**
2. **三角形是倒三角，顶点向下指向标高位置！**
3. **水位要加三条横杠！**
4. **lines 的 start/end 要 3D 坐标 [x, y, 0.0]**
5. **polylines 的 vertices 只要 2D 坐标 [x, y]**
6. **texts 的 position 要 3D 坐标 [x, y, 0.0]**
7. 标高文字保留两位小数
8. JSON 中不能有注释，不要有尾随逗号
