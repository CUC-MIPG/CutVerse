# Excel图表生成功能指南

本文档介绍Excel Executor的图表生成功能,包括支持的图表类型、使用方法和最佳实践。

## 📊 支持的图表类型

### 1. 柱状图和条形图

#### 簇状柱形图 (最常用)
```python
user_instruction = """
创建簇状柱形图,使用A1:B10的数据
- 图表标题: "销售对比"
- 位置: E2单元格
- 大小: 500x300像素
"""
```

**适用场景**:
- 对比不同类别的数值
- 展示销售额、产量等数据
- 多组数据的并列比较

#### 堆积柱形图
```python
user_instruction = """
创建堆积柱形图(chart type 52),使用A1:D10的数据
- 显示各部分占比
- 图表标题: "成本构成分析"
"""
```

**适用场景**:
- 展示构成关系
- 显示各部分对总体的贡献

### 2. 折线图

#### 基本折线图
```python
user_instruction = """
创建折线图,使用A1:C20的数据
- 图表标题: "销售趋势"
- X轴标题: "月份"
- Y轴标题: "销售额(万元)"
- 在底部显示图例
"""
```

**适用场景**:
- 展示随时间变化的趋势
- 多系列数据对比
- 预测分析

#### 带标记的折线图
```python
user_instruction = """
创建带标记的折线图(chart type 65)
- 突出显示数据点
- 便于精确读取数值
"""
```

### 3. 饼图

#### 标准饼图
```python
user_instruction = """
创建饼图,使用D1:E6的数据
- 图表标题: "市场份额分布"
- 显示数据标签和百分比
- 位置: J2单元格
- 大小: 400x400像素
"""
```

**适用场景**:
- 展示部分与整体的关系
- 市场份额分析
- 预算分配展示

**注意**: 饼图适用于类别不超过7个的情况

#### 圆环图
```python
user_instruction = """
创建圆环图(chart type 68),使用数据范围A1:B8
- 可以显示多个系列
- 中间留空更现代
"""
```

### 4. 散点图 (XY图)

```python
user_instruction = """
创建散点图(chart type -4169),使用A1:B50的数据
- 图表标题: "相关性分析"
- X轴: 广告投入
- Y轴: 销售收入
- 添加趋势线
"""
```

**适用场景**:
- 相关性分析
- 数据分布展示
- 科学实验数据可视化

### 5. 面积图

```python
user_instruction = """
创建面积图(chart type 1),使用A1:D15的数据
- 展示累积效果
- 强调变化幅度
"""
```

**适用场景**:
- 展示数量随时间的累积
- 强调总量的变化趋势

## 🎨 图表定制功能

### 基本设置

```python
user_instruction = """
创建柱状图,并进行以下设置:
- 数据源: A1:B10
- 图表标题: "销售统计" (字体14号,加粗)
- X轴标题: "产品类别"
- Y轴标题: "销售额(万元)"
- 图例位置: 底部
- 图表位置: E2单元格
- 图表大小: 宽600像素,高400像素
"""
```

### 数据标签

```python
user_instruction = """
创建柱状图并添加数据标签
- 在每个柱子顶部显示数值
- 数据标签字体: 10号,加粗
- 便于精确读取数据
"""
```

### 多图表组合

```python
user_instruction = """
在当前工作表创建两个图表:

1. 第一个图表(柱状图):
   - 数据: A1:B10
   - 标题: "销售额对比"
   - 位置: E2
   - 大小: 400x300

2. 第二个图表(饼图):
   - 数据: D1:E6
   - 标题: "市场份额"
   - 位置: E18
   - 大小: 400x300
"""
```

### 删除现有图表

```python
user_instruction = """
删除当前工作表中的所有图表,然后创建新的柱状图
"""
```

## 💡 最佳实践

### 1. 数据准备

✅ **推荐做法**:
- 确保数据范围连续且完整
- 第一行包含列标题
- 数值列不包含文本
- 日期格式统一

❌ **避免**:
- 数据中有大量空白单元格
- 混合数据类型
- 不规则的数据布局

### 2. 图表类型选择

| 数据特征 | 推荐图表类型 |
|---------|------------|
| 对比不同类别 | 柱状图、条形图 |
| 时间序列趋势 | 折线图 |
| 部分与整体 | 饼图、圆环图 |
| 两变量关系 | 散点图 |
| 累积效果 | 面积图、堆积柱形图 |

### 3. 图表位置和大小

**标准尺寸推荐**:
- 小图表: 400x300像素
- 中等图表: 500x350像素
- 大图表: 600x400像素

**位置建议**:
- 使用单元格引用 (如 "E2") 而不是像素坐标
- 确保图表不遮挡重要数据
- 多个图表保持对齐

### 4. 标题和标签

✅ **清晰的标题**:
```python
"创建图表,标题为'2024年第一季度销售额统计'"
```

✅ **有意义的坐标轴标签**:
```python
"X轴标题: '月份', Y轴标题: '销售额(万元)'"
```

### 5. 颜色和样式

**系统默认**:
- Excel会自动应用主题颜色
- 保持一致性和专业外观

**自定义**:
```python
user_instruction = """
创建柱状图,并设置:
- 第一个系列颜色为蓝色
- 第二个系列颜色为绿色
"""
```

## 📋 完整示例

### 示例1: 销售数据分析仪表板

```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

processor = SheetProcessor()

# 创建综合分析仪表板
result = processor.process_sheet(
    excel_path="sales_data.xlsx",
    sheet_name="Dashboard",
    user_instruction="""
    创建销售分析仪表板,包含以下图表:

    1. 柱状图 - 各地区销售额对比
       - 数据源: A1:B8 (地区和销售额)
       - 图表标题: "各地区销售额对比"
       - 位置: E2
       - 大小: 500x300
       - 添加数据标签

    2. 折线图 - 月度销售趋势
       - 数据源: D1:F13 (月份和三个产品系列)
       - 图表标题: "月度销售趋势"
       - X轴: "月份", Y轴: "销售额(万元)"
       - 位置: E20
       - 大小: 600x350
       - 显示图例

    3. 饼图 - 产品类别占比
       - 数据源: H1:I5 (产品类别和销售额)
       - 图表标题: "产品类别销售占比"
       - 位置: M2
       - 大小: 400x300
       - 显示百分比数据标签
    """,
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys(),
    execute_immediately=True
)

if result.success:
    print("✓ 仪表板创建成功!")
```

### 示例2: 趋势分析图表

```python
result = processor.process_sheet(
    excel_path="trend_analysis.xlsx",
    sheet_name="Trends",
    user_instruction="""
    基于A列到E列的数据(第1-25行)创建带标记的折线图

    要求:
    - 图表类型: 带标记的折线图
    - 图表标题: "季度业绩趋势分析" (14号字体,加粗)
    - X轴标题: "季度"
    - Y轴标题: "业绩指标"
    - 图例位置: 右侧
    - 网格线: 显示主要横向网格线
    - 图表位置: 从G2单元格开始
    - 图表大小: 宽700像素,高400像素
    """,
    language="PowerShell",
    execute_immediately=True
)
```

## 🔧 技术细节

### 图表类型常量

完整的图表类型常量已在 `codegen_template.md` 中定义。常用的包括:

- **51**: 簇状柱形图 (xlColumnClustered) ⭐ 最常用
- **4**: 折线图 (xlLine) ⭐ 趋势分析
- **5**: 饼图 (xlPie) ⭐ 占比分析
- **65**: 带标记的折线图 (xlLineMarkers)
- **-4169**: 散点图 (xlXYScatter)

### PowerShell代码结构

生成的图表创建代码遵循以下结构:

```powershell
# 1. 创建图表对象
$chartObj = $sheet.Shapes.AddChart2().Chart

# 2. 设置图表类型
$chartObj.ChartType = 51

# 3. 设置数据源
$chartObj.SetSourceData($sheet.Range("A1:B10"))

# 4. 配置标题
$chartObj.HasTitle = $true
$chartObj.ChartTitle.Text = "图表标题"

# 5. 配置坐标轴
$chartObj.Axes(1).HasTitle = $true
$chartObj.Axes(1).AxisTitle.Text = "X轴"

# 6. 设置位置和大小
$chartObj.Parent.Top = $sheet.Range("E2").Top
$chartObj.Parent.Left = $sheet.Range("E2").Left
$chartObj.Parent.Width = 500
$chartObj.Parent.Height = 300
```

## ❓ 常见问题

### Q1: 图表没有显示在预期位置?

**解决方案**: 使用单元格引用而不是像素坐标
```python
"将图表放置在E2单元格位置"  # ✅ 推荐
"图表位置: 左边距100像素,顶部50像素"  # ❌ 不推荐
```

### Q2: 如何更新现有图表的数据?

**解决方案**: 先删除旧图表,再创建新图表
```python
user_instruction = "删除所有现有图表,然后使用最新数据创建新的柱状图"
```

### Q3: 可以创建组合图表吗?

**可以**: 使用图表类型15 (xlCombo)
```python
user_instruction = """
创建组合图表(chart type 15)
- 第一个系列: 柱状图(销售额)
- 第二个系列: 折线图(增长率)
"""
```

### Q4: 如何设置图表样式?

**解决方案**: 在指令中明确说明格式要求
```python
user_instruction = """
创建柱状图,并设置:
- 图表样式: 简洁专业
- 字体: 微软雅黑
- 标题字号: 14
- 数据标签字号: 10
"""
```

## 🚀 下一步

1. **运行测试**: `python examples/test_chart_generation.py`
2. **查看模板**: 参考 `text_based/templates/codegen_template.md`
3. **实践**: 使用自己的数据创建图表

## 📚 参考资源

- Excel VBA Chart对象文档: [Microsoft官方文档](https://docs.microsoft.com/en-us/office/vba/api/excel.chart)
- Excel图表类型常量: [xlChartType枚举](https://docs.microsoft.com/en-us/office/vba/api/excel.xlcharttype)

---

**版本**: 1.0.0
**更新日期**: 2024-12-02
