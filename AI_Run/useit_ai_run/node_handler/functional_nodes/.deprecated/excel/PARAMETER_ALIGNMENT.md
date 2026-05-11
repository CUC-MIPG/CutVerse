# Excel Node 参数对齐文档

## 📋 流程概览

```
Step 1: 参数规划                    Step 2: 数据请求                   Step 3: 代码生成
└─ 规划 cua_request 参数  →  └─ 调用 _get_snapshot  →  └─ 生成 Excel 脚本
```

---

## 🎯 Step 1: 参数规划

### **目标**
根据 node 配置和 query，规划 `cua_request` 的参数，对齐 `_get_snapshot()` 的需求。

### **参数优先级**

| 参数 | 优先级 | 说明 |
|------|--------|------|
| `file_path` | node_data > query 提取 > "ACTIVE_WORKBOOK" | Excel 文件路径 |
| `sheet_name` | node_data > query 提取 > "Sheet1" | 工作表名称 |
| `table_range` | node_data | 表格范围（可选）|

### **输入**
- `node_data`: Node 配置
  ```json
  {
    "file_path": "C:\\data.xlsx",  // 可选
    "sheet_name": "Sheet1",         // 可选
    "table_range": "A1:F100"        // 可选
  }
  ```
- `query`: 用户输入的 prompt

### **输出**
- `file_path`: Excel 文件路径或 "ACTIVE_WORKBOOK"
- `sheet_name`: 工作表名称
- `table_range`: 表格范围（可选）

---

## 🔄 Step 2: 数据请求

### **目标**
发送 `cua_request`，调用 Local Engine 的 `ExcelController._get_snapshot()`

### **cua_request 参数映射**

| AI Run 参数 | Local Engine 参数 | 说明 |
|-------------|-------------------|------|
| `file_path` | `file_path` | 文件路径（支持 "ACTIVE_WORKBOOK"）|
| `specific_sheet` | `sheet_name` | 工作表名称 |
| `table_range` | `table_range` | 表格范围 |
| `max_rows` | `max_rows` | 最大行数（由 max_context_tokens 计算）|
| `include_formulas` | `include_formulas` | 是否包含公式（默认 True）|
| `include_formats` | `include_formats` | 是否包含格式（默认 False）|

### **cua_request 示例**
```json
{
  "type": "cua_request",
  "requestType": "excel_snapshot",
  "params": {
    "file_path": "ACTIVE_WORKBOOK",
    "specific_sheet": "Sheet1",
    "table_range": "A1:F100",
    "max_rows": 800,
    "include_formulas": true,
    "include_formats": false
  }
}
```

### **_get_snapshot 参数**
```python
async def _get_snapshot(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Required params:
        - file_path: Path to Excel file (or "ACTIVE_WORKBOOK")
        - sheet_name: Sheet name to read

    Optional params:
        - include_formulas: Include formulas (default: True)
        - include_formats: Include formatting (default: False)
        - max_rows: Maximum rows to read (default: None)
        - max_cols: Maximum columns to read (default: None)
        - table_range: Table range like "A1:F360" (overrides max_rows/max_cols)
    """
```

---

## 📊 完整参数流转示例

### **示例 1: 使用 node 配置**

```
User Input:
  query: "将第一列数值翻倍"
  node_data: {
    "file_path": "C:\\data.xlsx",
    "sheet_name": "Sales"
  }

↓ Step 1: 参数规划
  file_path: "C:\\data.xlsx"     ← 来自 node_data
  sheet_name: "Sales"            ← 来自 node_data
  table_range: None

↓ Step 2: cua_request
  {
    "file_path": "C:\\data.xlsx",
    "specific_sheet": "Sales",
    "max_rows": 800
  }

↓ Local Engine: _get_snapshot
  {
    "file_path": "C:\\data.xlsx",
    "sheet_name": "Sales",
    "max_rows": 800
  }

↓ Step 3: 代码生成
  使用获取的 Sheet 数据 + query 生成代码
```

### **示例 2: 从 query 提取**

```
User Input:
  query: "打开 C:\\report.xlsx 的 Sheet2，统计总和"
  node_data: {}

↓ Step 1: 参数规划
  file_path: "C:\\report.xlsx"   ← 从 query 提取
  sheet_name: "Sheet2"           ← 从 query 提取
  table_range: None

↓ Step 2 & Step 3: ...
```

### **示例 3: 使用活动工作簿**

```
User Input:
  query: "计算平均值"
  node_data: {}

↓ Step 1: 参数规划
  file_path: "ACTIVE_WORKBOOK"   ← 默认值
  sheet_name: "Sheet1"           ← 默认值
  table_range: None

↓ Step 2: cua_request
  {
    "file_path": "ACTIVE_WORKBOOK",
    "specific_sheet": "Sheet1",
    "max_rows": 800
  }

↓ Local Engine: _get_snapshot
  检测到 "ACTIVE_WORKBOOK"
  调用 get_active_workbook_path()
  获取真实路径: "C:\\Users\\xxx\\Document.xlsx"

  {
    "file_path": "C:\\Users\\xxx\\Document.xlsx",
    "sheet_name": "Sheet1",
    "max_rows": 800
  }
```

---

## ✅ 参数验证检查清单

### Step 1 输出检查
- [ ] `file_path` 不为空（可以是 "ACTIVE_WORKBOOK"）
- [ ] `sheet_name` 不为空

### Step 2 cua_request 检查
- [ ] `params.file_path` 存在
- [ ] `params.specific_sheet` 存在
- [ ] `params.max_rows` 合理（0 < max_rows <= 1000）

### Local Engine _get_snapshot 检查
- [ ] 参数映射正确（specific_sheet → sheet_name）
- [ ] "ACTIVE_WORKBOOK" 正确处理
- [ ] 返回的 SheetContent 包含 dimensions, data, merged_cells

---

## 🐛 调试提示

### 查看 logger 输出

1. **excel_param_planning_input.json**
   - 检查 `query` 是否为空
   - 检查 `node_data.instruction` 是否正确

2. **excel_param_planning_output.json**
   - 确认 `file_path` 不为空
   - 确认 `sheet_name` 不为空

3. **excel_data_request_input.json**
   - 确认参数传递正确

4. **excel_data_request_output.json**
   - 检查 `dimensions.rows` 和 `dimensions.cols` 不为 0
   - 查看 `sample_data` 确认数据正确读取

5. **excel_code_gen_input.json**
   - 确认 `query` 存在
   - 确认 `sheet_dimensions` 有效

6. **excel_code_gen_output.json**
   - 检查 `success` 状态
   - 查看 `generated_code` 是否生成
