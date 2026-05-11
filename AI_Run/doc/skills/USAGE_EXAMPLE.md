# Skills 功能使用示例

## 快速开始

### 1. 创建一个 Skill

在项目目录下创建 skill：

```bash
mkdir -p .agent/skills/excel-advanced
cd .agent/skills/excel-advanced
```

创建 `SKILL.md`：

```markdown
---
name: excel-advanced
description: Advanced Excel data analysis and visualization
context: excel
license: MIT
---

# Excel Advanced Operations

## Purpose

This skill provides advanced Excel operations including:
- Pivot table creation
- Chart generation
- Data analysis
- Conditional formatting

## Available Scripts

The following scripts are available for reference:

- `scripts/pivot_table.py` - Create and configure pivot tables
- `scripts/create_charts.py` - Generate various chart types
- `scripts/data_analysis.py` - Statistical analysis functions
- `references/excel_com_api.md` - Excel COM API reference

## Quick Examples

### Create a Pivot Table

To create a pivot table, you can reference the `scripts/pivot_table.py` file.
The basic steps are:
1. Select source data range
2. Create PivotCache
3. Create PivotTable
4. Configure fields

### Generate Charts

For chart creation, see `scripts/create_charts.py`.
Common chart types:
- Line charts (xlLine)
- Bar charts (xlBarClustered)
- Pie charts (xlPie)

## Best Practices

1. Always validate data ranges before operations
2. Use error handling for COM operations
3. Clean up COM objects properly
4. Save workbook after major changes
```

创建辅助脚本 `scripts/pivot_table.py`：

```python
# scripts/pivot_table.py
"""
Create Pivot Table Example

This script shows how to create a pivot table from Excel data
"""

def create_pivot_table_example():
    code = '''
    # Connect to Excel
    $excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
    $wb = $excel.ActiveWorkbook
    $sourceSheet = $wb.Worksheets.Item(1)

    # Define source range
    $sourceRange = $sourceSheet.Range("A1:D100")

    # Create pivot cache
    $pivotCache = $wb.PivotCaches().Create(1, $sourceRange)

    # Create pivot table on new sheet
    $pivotSheet = $wb.Worksheets.Add()
    $pivotSheet.Name = "PivotAnalysis"
    $pivotTable = $pivotCache.CreatePivotTable($pivotSheet.Range("A3"), "PivotTable1")

    # Configure fields
    $pivotTable.PivotFields("Category").Orientation = 1  # xlRowField
    $pivotTable.PivotFields("Amount").Orientation = 4    # xlDataField

    Write-Host "Pivot table created successfully"
    '''
    return code

# Usage: AI can read this file via read_file tool to get the complete example
```

### 2. 配置 Workflow

在 workflow JSON 中使用 skill：

```json
{
  "nodes": [
    {
      "id": "analyze_sales",
      "type": "computer-use-excel",
      "data": {
        "title": "分析销售数据",
        "instruction": "创建一个按类别汇总的数据透视表，并生成柱状图",
        "skills": ["excel-advanced"]
      }
    }
  ]
}
```

### 3. 运行 Workflow

Skills 会自动加载：

```
[step] Loading skill: excel-advanced
[step] ✓ Skill loaded: excel-advanced
  Base directory: D:\develop\project\.agent\skills\excel-advanced
  (SKILL.md only. Other files available for AI to read.)
[ExcelNodeHandlerV2] ✓ Skills loaded: excel-advanced
  (SKILL.md content will be added to prompt)
  (Other skill files available for AI to read via read_file tool)
```

AI 会看到 SKILL.md 的内容，当需要具体实现时，会使用 read_file tool 读取：

```
AI: I need to create a pivot table. Let me read the detailed implementation.
Tool Call: read_file("D:\develop\project\.agent\skills\excel-advanced\scripts\pivot_table.py")
```

---

## 多个 Skills

### 组合使用

```json
{
  "data": {
    "instruction": "分析 Excel 数据并生成 PDF 报告",
    "skills": [
      "excel-advanced",
      "data-visualization",
      "pdf-generation"
    ]
  }
}
```

AI 会看到所有 skills 的 SKILL.md，并可以按需读取它们的资源文件。

---

## Skill 目录结构最佳实践

推荐的完整结构：

```
excel-advanced/
├── SKILL.md                    # 必需 - 主入口
├── README.md                   # 可选 - 开发者文档
├── scripts/                    # 可选 - 示例脚本
│   ├── pivot_table.py
│   ├── create_charts.py
│   ├── data_analysis.py
│   └── conditional_format.py
├── references/                 # 可选 - 参考文档
│   ├── excel_com_api.md
│   ├── chart_types.md
│   └── best_practices.md
└── examples/                   # 可选 - 示例数据
    └── sample_workflow.json
```

---

## SKILL.md 编写技巧

### 好的写法 ✅

```markdown
## Available Resources

To create a pivot table, see `scripts/pivot_table.py`.
To generate charts, see `scripts/create_charts.py`.
For API reference, see `references/excel_com_api.md`.
```

清晰告诉 AI 有哪些资源可用，让 AI 自己决定是否读取。

### 不好的写法 ❌

```markdown
## Implementation

[将整个 pivot_table.py 的代码粘贴到这里 - 100+ 行]
```

不要在 SKILL.md 中粘贴大量代码，这会浪费 tokens。

---

## 调试技巧

### 1. 查看日志

日志会显示 skills 加载情况：

```
[step] Loading skill: excel-advanced
[step] ✓ Skill loaded: excel-advanced
  Base directory: ...
  (SKILL.md only. Other files available for AI to read.)
```

### 2. 验证 Skill 是否存在

```python
from useit_ai_run.skills.skill_loader import SkillLoader

skills = SkillLoader.list_all_skills()
for skill in skills:
    print(f"{skill['name']}: {skill['path']}")
```

### 3. 测试 Skill 加载

```python
from useit_ai_run.skills.skill_loader import SkillLoader

skill = SkillLoader.load_skill("excel-advanced")
if skill:
    print(f"Loaded: {skill.metadata.name}")
    print(f"Base dir: {skill.base_dir}")
    print(f"Content preview: {skill.content[:200]}")
else:
    print("Skill not found")
```

---

## 常见问题

### Q: Skill 没有被加载？

**A:** 检查：
1. Skill 目录是否在搜索路径中？
2. 是否存在 `SKILL.md` 文件？
3. YAML frontmatter 格式是否正确？
4. workflow JSON 中 `skills` 字段是否配置？

### Q: AI 没有读取我的脚本文件？

**A:** 这是正常的！
- AI 会先看 SKILL.md
- 只有在需要时才读取其他文件
- 确保 SKILL.md 中清楚地说明了哪些文件可用

### Q: 如何让 AI 更可能读取某个文件？

**A:** 在 SKILL.md 中明确说明：
```markdown
## Important: Data Analysis Functions

**You should read `scripts/data_analysis.py`** for statistical analysis functions.
This file contains essential utilities for:
- Mean, median, mode calculations
- Standard deviation
- Correlation analysis
```

### Q: Skills 会影响性能吗？

**A:** 不会！
- 只加载 SKILL.md（通常很小）
- 使用缓存机制
- 其他文件按需读取
- KV cache 友好

---

## 高级用法

### 条件性 Skills

根据不同场景使用不同 skills：

```json
{
  "nodes": [
    {
      "id": "basic_task",
      "type": "computer-use-excel",
      "data": {
        "instruction": "简单数据整理",
        "skills": []
      }
    },
    {
      "id": "advanced_task",
      "type": "computer-use-excel",
      "data": {
        "instruction": "复杂数据分析",
        "skills": ["excel-advanced", "statistics"]
      }
    }
  ]
}
```

### 自定义 Skill 目录

在项目中使用自定义位置：

```
project/
├── .agent/skills/          # 推荐：项目特定 skills
│   └── custom-analysis/
└── .claude/skills/         # 备用：Claude 特定 skills
    └── experimental/
```

---

## 示例 Workflows

完整的示例参见：
- `examples/excel_with_skills.json` - Excel 数据分析
- `examples/multi_skills.json` - 多 skill 组合

---

## 贡献 Skills

如果你创建了有用的 skill，可以：
1. 清理和文档化
2. 测试功能
3. 提交到团队 skills 库
4. 分享给其他开发者

---

## 总结

Skills 功能的核心理念：
- 📖 **SKILL.md 是目录** - 告诉 AI 有什么
- 🔍 **按需读取** - AI 决定读什么
- ⚡ **高效** - 不浪费 tokens
- 🔧 **灵活** - 易于扩展和组合

Happy Coding! 🎉
