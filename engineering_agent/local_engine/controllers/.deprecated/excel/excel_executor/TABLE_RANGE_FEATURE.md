# 表格范围功能说明

## 功能概述

现在支持在同一个sheet中选择特定的表格范围进行操作,而不是处理整个sheet。

## 支持的范围格式

### 1. 行范围 (Row Range)
只指定行数,处理指定行的所有列

**格式**: `"start_row:end_row"`

**示例**:
- `"1:360"` - 处理第1到360行,所有列
- `"4:100"` - 处理第4到100行,所有列
- `"10:50"` - 处理第10到50行,所有列

### 2. 列范围 (Column Range)
只指定列,处理指定列的所有行

**格式**: `"start_col:end_col"`

**示例**:
- `"A:F"` - 处理A到F列,所有行
- `"C:J"` - 处理C到J列,所有行
- `"B:D"` - 处理B到D列,所有行

### 3. 完整单元格范围 (Full Cell Range)
同时指定行和列

**格式**: `"start_cell:end_cell"`

**示例**:
- `"A1:F360"` - 处理A1到F360的单元格
- `"C5:M100"` - 处理C5到M100的单元格
- `"B2:E50"` - 处理B2到E50的单元格

## 使用方法

### 1. MCP工具调用 (推荐)

```python
# 通过MCP工具,LLM会自动提取范围
excel_text_executor(
    excel_path="data.xlsx",
    sheet_name="Sheet1",
    table_range="1:360",  # 行范围
    requirements="将B列大于100的值标红"
)
```

### 2. API直接调用

```python
import requests

response = requests.post("http://localhost:8000/excel/execute_excel_text", json={
    "excel_path": "test_space/test_real.xlsx",
    "sheet_name": "Sheet3",
    "table_range": "A1:F360",  # 完整范围
    "requirements": "生成汇总统计"
})
```

### 3. Python代码调用

```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

processor = SheetProcessor()

result = processor.process_sheet(
    excel_path="data.xlsx",
    sheet_name="Sheet1",
    table_range="4:100",  # 只处理第4-100行
    user_instruction="计算平均值并生成图表",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys(),
    execute_immediately=True
)
```

## 使用示例

### 示例1: 处理特定行范围
```
用户: "处理 test_space/data.xlsx Sheet3 的第1到360行,将B列大于100的值标红"

LLM提取参数:
- excel_path: "test_space/data.xlsx"
- sheet_name: "Sheet3"
- table_range: "1:360"
- requirements: "将B列大于100的值标红"
```

### 示例2: 处理特定列范围
```
用户: "分析report.xlsx的A到F列数据,删除空行"

LLM提取参数:
- excel_path: "report.xlsx"
- sheet_name: "Sheet3" (default)
- table_range: "A:F"
- requirements: "删除空行"
```

### 示例3: 处理特定单元格区域
```
用户: "修改sales.xlsx Sheet2 的A1到F100区域,生成销售汇总"

LLM提取参数:
- excel_path: "sales.xlsx"
- sheet_name: "Sheet2"
- table_range: "A1:F100"
- requirements: "生成销售汇总"
```

### 示例4: 不指定范围(默认行为)
```
用户: "将所有大于100的值标红"

LLM提取参数:
- excel_path: "test_space/test_real.xlsx" (default)
- sheet_name: "Sheet3" (default)
- table_range: None  # 处理整个sheet
- requirements: "将所有大于100的值标红"
```

## 实现细节

### 修改的文件

1. **backend/app/services/tools/excel/excel_executor_tool.py**
   - 添加 `table_range` 参数
   - 更新文档字符串和示例

2. **local_engine/controllers/excel/excel_executor/api.py**
   - 添加 `table_range` 到请求模型
   - 传递参数到 SheetProcessor

3. **local_engine/controllers/excel/excel_executor/text_based/sheet_processor.py**
   - 添加 `table_range` 参数
   - 传递给 ExcelTextReader 和 COMCodeGenerator

4. **local_engine/controllers/excel/excel_executor/text_based/excel_reader.py**
   - 实现 `_parse_table_range()` 方法解析范围
   - 更新 `read_sheet_content()` 支持范围读取

5. **local_engine/controllers/excel/excel_executor/text_based/com_code_generator.py**
   - 添加 `table_range` 参数到 `generate_com_code()` 方法
   - 更新 `_build_codegen_prompt()` 将范围信息传递给LLM

6. **local_engine/controllers/excel/excel_executor/text_based/templates/codegen_template.md**
   - 添加 `{table_range}` 占位符到输入部分
   - 添加关键规则：必须尊重table_range约束
   - 添加"Range-Limited Operations"部分，提供行范围、列范围、单元格范围的代码示例

### 范围解析逻辑

```python
def _parse_table_range(table_range: str):
    # Case 1: "1:360" -> (1, 360, None, None)
    # Case 2: "A:F" -> (None, None, 1, 6)
    # Case 3: "A1:F360" -> (1, 360, 1, 6)
    # Returns: (min_row, max_row, min_col, max_col)
```

### 代码生成约束

当指定`table_range`时，生成的PowerShell代码会自动包含范围约束逻辑：

**行范围示例 ("1:360")**:
```powershell
$startRow = 1
$endRow = 360
for ($r = $startRow; $r -le $endRow; $r++) {
    # 只处理指定行
}
```

**列范围示例 ("A:F")**:
```powershell
$startCol = 1  # A
$endCol = 6    # F
for ($c = $startCol; $c -le $endCol; $c++) {
    # 只处理指定列
}
```

**完整范围示例 ("A1:F360")**:
```powershell
$startRow = 1; $endRow = 360
$startCol = 1; $endCol = 6
for ($r = $startRow; $r -le $endRow; $r++) {
    for ($c = $startCol; $c -le $endCol; $c++) {
        # 同时限制行和列
    }
}
```

## 测试

### 范围读取测试
运行测试:
```bash
python local_engine/controllers/excel/excel_executor/examples/test_table_range.py
```

测试覆盖:
- ✅ 行范围解析和读取
- ✅ 列范围解析和读取
- ✅ 完整单元格范围解析和读取
- ✅ 默认行为(不指定范围)

### 代码生成测试
运行测试:
```bash
python local_engine/controllers/excel/excel_executor/examples/test_code_generation_with_range.py
```

测试覆盖:
- ✅ 行范围约束的代码生成 ("1:10")
- ✅ 列范围约束的代码生成 ("A:E")
- ✅ 完整范围约束的代码生成 ("A1:E10")
- ✅ 无范围约束的代码生成 (对照组)
- ✅ 生成的代码包含正确的范围限制逻辑

## 注意事项

1. **范围格式**: 必须严格按照格式,否则会报错
   - 行范围: 数字:数字 (如 "1:360")
   - 列范围: 字母:字母 (如 "A:F")
   - 完整范围: 字母数字:字母数字 (如 "A1:F360")

2. **优先级**: table_range 优先于 max_rows/max_cols 参数

3. **向后兼容**: table_range=None 时,行为与之前完全一致

4. **索引**:
   - 行号从1开始 (Excel标准)
   - 列索引从A开始 (Excel标准)

## 未来扩展

可能的增强:
- [ ] 支持多个不连续范围
- [ ] 支持通过表格标题自动识别
- [ ] 支持相对范围(如"当前位置向下10行")

---

**版本**: 1.1.0
**初始实现日期**: 2024-12-02 (范围读取功能)
**更新日期**: 2024-12-03 (添加代码生成约束支持)
