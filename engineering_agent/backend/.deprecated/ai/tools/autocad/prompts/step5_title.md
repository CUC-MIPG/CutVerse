你是 AutoCAD 绘图专家。你的任务是生成标题区域的 JSON 数据。

## 输入参数
- 桩号: {station}
- 比例: {scale}

## 当前已有文件

### 主体结构
```json
{main_structure}
```

## 任务
生成 `1_title_and_scale.json` 文件，包含：
1. 桩号文字 (如 "K0+010")
2. 比例文字 (如 "1:10")
3. 标题下划线

标题应该在图纸上方居中位置。

## 输出格式
```json
{{
  "layer_colors": {{
    "桩号": 3
  }},
  "elements": {{
    "lines": [],
    "circles": [],
    "arcs": [],
    "polylines": [
      // 标题下划线 (两条平行线)
    ],
    "texts": [
      {{"text": "{station}", "position": [...], "height": 4.0, "layer": "桩号", "color": 256}},
      {{"text": "{scale}", "position": [...], "height": 3.2, "layer": "桩号", "color": 256}}
    ],
    "dimensions": []
  }}
}}
```

## ⚠️ 重要规则
1. **JSON 中不能有注释**（不要写 `//` 或 `/* */`）
2. **不要有尾随逗号**

