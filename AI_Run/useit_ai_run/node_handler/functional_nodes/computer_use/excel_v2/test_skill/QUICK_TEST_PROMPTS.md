# Excel Skills 快速测试 Prompts

直接复制以下 prompts 到你的前端 agent 测试。

---

## 🎯 完整测试流程（推荐）

**复制此 Prompt 一次性测试所有功能**：

```
D:\develop\Useit-New\test.xlsx2. 【执行脚本 - execute_script】
   使用 create_column_chart.ps1 脚本创建柱状图：

我想测试 Excel 的 Skills 功能。请按以下步骤操作：

1. 【准备数据 - execute_code】
   在 Excel 中创建测试数据：
   - A1:C1 为表头：Month, Sales, Profit
   - A2:A6 填充：Jan, Feb, Mar, Apr, May
   - B2:B6 填充：100, 150, 200, 180, 220
   - C2:C6 填充：30, 45, 60, 50, 70



4. 【自定义代码 - execute_code】
   让第一列变成红色

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
请逐步执行，每完成一步都告诉我结果。
```

---

## 📝 单独测试（分步骤）

### Step 1: 测试 execute_code（准备数据）

```
请在 Excel 中创建以下测试数据：
- A1=Month, B1=Sales, C1=Profit
- A2:A6 填充 Jan, Feb, Mar, Apr, May
- B2:B6 填充 100, 150, 200, 180, 220
- C2:C6 填充 30, 45, 60, 50, 70

使用 PowerShell COM 代码完成。
```

### Step 2: 测试 read_file

```
我需要了解如何在 Excel 中创建图表。
请读取 scripts/chart_examples.py 文件，学习图表创建的示例代码。
读取后告诉我文件中包含哪些图表类型的示例。

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### Step 3: 测试 execute_script

```
使用 create_column_chart.ps1 脚本创建一个柱状图：
- 数据范围：A1:B6
- 图表标题：Monthly Sales
- 图表位置：左边距 200，顶部 50
- 图表大小：宽 450，高 300

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### Step 4: 测试 execute_code（图表修改）

```
为刚才创建的图表添加数据标签，显示每个柱子的数值。
使用 PowerShell COM 代码实现。
```

---

## 🚀 最简测试（30秒快速验证）

### 仅测试 execute_script

```
请使用 create_column_chart.ps1 脚本创建柱状图。
数据范围 A1:B6，标题 "Test Chart"。
注意：skill_id=66666666 已加载。
```

**预期**: AI 直接调用脚本，Excel 中出现图表。

---

## 🔍 验证要点

测试时注意观察：

### 1. execute_code
- ✅ 看到 `tool_call` 事件，`name: "execute_code"`
- ✅ `args.code` 包含完整 PowerShell 代码
- ✅ Excel 数据正确填充

### 2. read_file
- ✅ 看到 `tool_call` 事件，`name: "read_file"`
- ✅ `args.FilePath: "scripts/chart_examples.py"`
- ✅ AI 能描述文件内容（COLUMN_CHART, PIE_CHART 等）

### 3. execute_script
- ✅ 看到 `tool_call` 事件，`name: "execute_script"`
- ✅ `args.skill_id: "66666666"`
- ✅ `args.script_path: "scripts/create_column_chart.ps1"`
- ✅ `args.parameters` 包含正确参数
- ✅ Excel 中出现图表

---

## ❌ 常见问题

### AI 不使用 execute_script？

**解决**: 明确告诉 AI 使用脚本：
```
使用 create_column_chart.ps1 脚本（不要生成新代码）
```

### 脚本执行失败？

**检查**:
1. Excel 是否打开？
2. Excel 中是否有数据（A1:B6）？
3. 查看 Local Engine 日志

### 找不到脚本？

**确认路径**:
- Skills 目录：`D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666\`
- 脚本存在：`scripts\create_column_chart.ps1`

---

## 📊 测试结果示例

### 成功的日志输出（execute_script）

```json
{
  "type": "tool_call",
  "name": "execute_script",
  "args": {
    "skill_id": "66666666",
    "script_path": "scripts/create_column_chart.ps1",
    "parameters": {
      "DataRange": "A1:B6",
      "ChartTitle": "Monthly Sales",
      "ChartLeft": 200,
      "ChartTop": 50,
      "ChartWidth": 450,
      "ChartHeight": 300
    },
    "language": "PowerShell"
  }
}
```

### 成功的执行结果

```json
{
  "execution": {
    "success": true,
    "output": "Column chart created successfully!...",
    "error": null,
    "return_code": 0
  },
  "snapshot": {
    "workbook_info": {...},
    "content": {
      "current_sheet": {
        "charts": [
          {
            "name": "Chart 1",
            "title": "Monthly Sales"
          }
        ]
      }
    }
  }
}
```

---

## 💡 提示

1. **先打开 Excel** 并准备好数据
2. **使用完整 Prompt** 可以一次测试所有功能
3. **查看日志** 确认 action 类型（execute_code vs execute_script）
4. **skill_id** 默认使用 66666666（测试 skill）
