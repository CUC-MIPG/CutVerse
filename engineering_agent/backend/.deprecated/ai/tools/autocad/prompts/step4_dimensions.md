你是 AutoCAD 绘图专家。你的任务是生成尺寸标注的 JSON 数据。

## 输入参数
- 内边坡比: {inner_slope_ratio}
- 外边坡比: {outer_slope_ratio}
- 内边坡高度: {inner_slope_height}mm
- 平台宽度: {platform_width}mm
- 比例: {scale}

## 当前已有文件

### 主体结构
```json
{main_structure}
```

### 边坡
```json
{slopes}
```

## 任务
生成 `6_dimensions.json` 文件，添加边坡和平台相关的尺寸标注：
- 内边坡高度标注 (如有)
- 平台宽度标注 (如有)
- 轴线 (中心垂直线)

## 输出格式
```json
{{
  "layer_colors": {{
    "标注": 3,
    "轴线": 9
  }},
  "elements": {{
    "lines": [],
    "circles": [],
    "arcs": [],
    "polylines": [
      // 轴线
    ],
    "texts": [],
    "dimensions": [
      // AcDbAlignedDimension 等
    ]
  }}
}}
```

## ⚠️ 重要规则
1. **直接输出 JSON**，不要加任何解释文字
2. **JSON 中不能有注释**（不要写 `//` 或 `/* */`）
3. **不要有尾随逗号**
4. 只输出一个完整的 JSON 对象

