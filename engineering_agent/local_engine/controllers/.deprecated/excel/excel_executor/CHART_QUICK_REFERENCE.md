# Excel图表生成快速参考

## 🎯 常用图表类型代码

### 柱状图 (最常用) ⭐
```python
user_instruction = """
创建簇状柱形图,使用A1:B10的数据
- 图表标题: "销售统计"
- 位置: E2
- 大小: 500x300
"""
```

### 折线图 (趋势分析) ⭐
```python
user_instruction = """
创建带标记的折线图,使用A1:C20的数据
- 图表标题: "月度趋势"
- X轴标题: "月份"
- Y轴标题: "销售额"
- 图例: 底部
- 位置: F2
"""
```

### 饼图 (占比分析) ⭐
```python
user_instruction = """
创建饼图,使用D1:E6的数据
- 图表标题: "市场份额"
- 显示百分比标签
- 位置: J2
- 大小: 400x400
"""
```

### 散点图 (相关性)
```python
user_instruction = """
创建散点图,使用A1:B50的数据
- 图表标题: "相关性分析"
- X轴: "投入"
- Y轴: "产出"
- 位置: E15
"""
```

## 📊 图表类型常量速查

| 类型 | 常量值 | 说明 | 适用场景 |
|-----|--------|------|---------|
| xlColumnClustered | 51 | 簇状柱形图 | 类别对比 ⭐ |
| xlLine | 4 | 折线图 | 趋势分析 ⭐ |
| xlPie | 5 | 饼图 | 占比分析 ⭐ |
| xlLineMarkers | 65 | 带标记折线图 | 精确趋势 |
| xlBarClustered | 57 | 簇状条形图 | 横向对比 |
| xlArea | 1 | 面积图 | 累积趋势 |
| xlXYScatter | -4169 | 散点图 | 相关分析 |
| xlColumnStacked | 52 | 堆积柱形图 | 构成分析 |
| xlDoughnut | 68 | 圆环图 | 多层占比 |
| xlRadar | 73 | 雷达图 | 多维对比 |

## 🎨 图表定制速查

### 标题设置
```python
"- 图表标题: '销售分析' (字体14号,加粗)"
```

### 坐标轴
```python
"- X轴标题: '月份'"
"- Y轴标题: '销售额(万元)'"
```

### 图例
```python
"- 图例位置: 底部"  # 或: 右侧、左侧、顶部
```

### 数据标签
```python
"- 显示数据标签"
"- 显示百分比标签"  # 饼图专用
```

### 位置和大小
```python
"- 位置: E2单元格"
"- 大小: 宽500像素,高300像素"
```

## 🔧 常用操作

### 删除现有图表
```python
"删除当前工作表的所有图表"
```

### 创建多个图表
```python
user_instruction = """
创建两个图表:
1. 柱状图: 数据A1:B10, 位置E2
2. 饼图: 数据D1:E6, 位置E20
"""
```

### 指定图表类型
```python
"创建图表类型为51(簇状柱形图)"
"创建图表类型为4(折线图)"
```

## 📏 推荐尺寸

| 用途 | 宽度 | 高度 |
|-----|------|------|
| 小图表 | 400px | 300px |
| 标准图表 | 500px | 350px |
| 大图表 | 600px | 400px |
| 宽屏图表 | 700px | 350px |
| 方形图表 (饼图) | 400px | 400px |

## 💡 一行指令示例

### 快速柱状图
```python
"使用A1:B10创建柱状图,标题'销售对比',位置E2"
```

### 快速折线图
```python
"使用A1:C20创建折线图显示趋势,位置F2"
```

### 快速饼图
```python
"使用D1:E6创建饼图显示占比,位置J2"
```

## 🎯 最佳实践提示

✅ **数据准备**
- 第一行为标题
- 数据连续无空白
- 数值列纯数字

✅ **图表选择**
- 对比 → 柱状图
- 趋势 → 折线图
- 占比 → 饼图
- 相关 → 散点图

✅ **位置布局**
- 使用单元格引用
- 避免遮挡数据
- 多图表对齐

✅ **标题标签**
- 简洁明确
- 包含单位
- 易于理解

## 🚀 完整示例

### 基础用法
```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

processor = SheetProcessor()

result = processor.process_sheet(
    excel_path="data.xlsx",
    sheet_name="Sheet1",
    user_instruction="使用A1:B10创建柱状图,标题'月度销售',位置E2",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys(),
    execute_immediately=True
)
```

### 高级用法
```python
result = processor.process_sheet(
    excel_path="analysis.xlsx",
    sheet_name="Dashboard",
    user_instruction="""
    创建销售分析仪表板:

    1. 柱状图: A1:B12 → E2 (500x300)
       标题: "各地区销售额"

    2. 折线图: D1:F13 → E18 (600x350)
       标题: "月度趋势"
       X轴: "月份", Y轴: "销售额"

    3. 饼图: H1:I6 → M2 (400x400)
       标题: "产品占比"
       显示百分比
    """,
    language="PowerShell",
    execute_immediately=True
)
```

---

**提示**: 详细文档请查看 `CHART_GENERATION.md`
