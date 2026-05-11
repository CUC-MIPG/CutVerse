# Excel Skills 功能测试指南

## 测试环境准备

### 1. 确认 Skills 目录
- **路径**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666\`
- **内容**:
  - `SKILL.md` - Skill 说明文档
  - `scripts/chart_examples.py` - 参考代码示例
  - `scripts/create_column_chart.ps1` - 柱状图脚本
  - `scripts/create_line_chart.ps1` - 折线图脚本
  - `scripts/create_pie_chart.ps1` - 饼图脚本

### 2. 打开 Excel
- 打开一个新的 Excel 工作簿
- 或使用已有工作簿

---

## 测试场景 1: 准备测试数据（execute_code）

### 测试目标
验证 `execute_code` 功能（AI 生成完整代码并执行）

### 测试 Prompt

```
请在 Excel 中创建以下测试数据：
- A1=Month, B1=Sales, C1=Profit
- A2:A6 填充 Jan, Feb, Mar, Apr, May
- B2:B6 填充 100, 150, 200, 180, 220
- C2:C6 填充 30, 45, 60, 50, 70

使用 PowerShell COM 代码完成。
```

### 预期行为
- AI 使用 `execute_code` action
- 生成完整的 PowerShell 代码
- 执行后 Excel 中出现数据表格

### 验证方法
- 检查 Excel A1:C6 是否包含正确数据
- 查看执行日志确认使用了 `execute_code`

---

## 测试场景 2: 读取参考文件（read_file）

### 测试目标
验证 `read_file` 功能（AI 读取 skill 中的参考文件）

### 测试 Prompt

```
我需要了解如何在 Excel 中创建图表。
请读取 scripts/chart_examples.py 文件，学习图表创建的示例代码。
读取后告诉我文件中包含哪些图表类型的示例。

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### 预期行为
- AI 使用 `read_file` action
- FilePath: `scripts/chart_examples.py`
- 读取成功后，AI 能够总结文件内容

### 验证方法
- 查看日志确认发送了 `read_file` tool_call
- AI 能描述文件中的图表类型（COLUMN_CHART, LINE_CHART, PIE_CHART 等）

---

## 测试场景 3: 执行预写脚本（execute_script）

### 测试目标
验证 `execute_script` 功能（AI 选择脚本并传递参数）

### 测试 Prompt

```
使用 create_column_chart.ps1 脚本创建一个柱状图：
- 数据范围：A1:B6
- 图表标题：Monthly Sales
- 图表位置：左边距 200，顶部 50
- 图表大小：宽 450，高 300

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### 预期行为
- AI 使用 `execute_script` action
- ScriptPath: `scripts/create_column_chart.ps1`
- Parameters:
  ```json
  {
    "DataRange": "A1:B6",
    "ChartTitle": "Monthly Sales",
    "ChartLeft": 200,
    "ChartTop": 50,
    "ChartWidth": 450,
    "ChartHeight": 300
  }
  ```

### 验证方法
- 查看日志确认发送了 `execute_script` tool_call
- 检查参数是否正确传递
- Excel 中出现柱状图

---

## 测试场景 4: 自定义代码修改图表（execute_code）

### 测试目标
验证在使用 skill 后，仍可使用 `execute_code` 执行自定义操作

### 测试 Prompt

```
为刚才创建的图表添加数据标签，显示每个柱子的数值。
使用 PowerShell COM 代码实现。
```

### 预期行为
- AI 使用 `execute_code` action
- 生成访问图表的 PowerShell 代码
- 为图表系列添加数据标签

### 验证方法
- 查看日志确认使用了 `execute_code`
- Excel 图表上出现数据标签

---

## 测试场景 5: 混合使用（read_file + execute_script）

### 测试目标
验证 AI 能够先读取参考文件，再使用脚本

### 测试 Prompt

```
我想创建一个折线图显示销售趋势。
请先读取 scripts/chart_examples.py 了解折线图的创建方式，
然后使用 create_line_chart.ps1 脚本创建折线图：
- 数据范围：A1:B6
- 图表标题：Sales Trend
- 显示标记点
- 图表位置：左边距 200，顶部 400

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### 预期行为
1. 第一步：AI 使用 `read_file` 读取 `scripts/chart_examples.py`
2. 第二步：AI 使用 `execute_script` 执行 `scripts/create_line_chart.ps1`

### 验证方法
- 查看执行步骤顺序
- 确认读取文件后才执行脚本
- Excel 中出现带标记的折线图

---

## 测试场景 6: 错误处理（脚本不存在）

### 测试目标
验证错误处理机制

### 测试 Prompt

```
使用 create_bar_chart.ps1 脚本创建条形图。
数据范围：A1:B6

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
```

### 预期行为
- AI 尝试使用 `execute_script`
- ScriptPath: `scripts/create_bar_chart.ps1`（不存在）
- Local Engine 返回错误：`"Script not found"`
- AI 能够识别错误并回退到 `execute_code` 模式

### 验证方法
- 查看错误日志
- AI 是否能优雅地处理错误

---

## 完整测试流程（推荐）

### 一次性测试所有功能

**Prompt**:

```
我想测试 Excel 的 Skills 功能。请按以下步骤操作：

1. 【准备数据 - execute_code】
   在 Excel 中创建测试数据：
   - A1:C1 为表头：Month, Sales, Profit
   - A2:A6 填充：Jan, Feb, Mar, Apr, May
   - B2:B6 填充：100, 150, 200, 180, 220
   - C2:C6 填充：30, 45, 60, 50, 70

2. 【读取参考 - read_file】
   读取 scripts/chart_examples.py 文件，了解图表创建方法。

3. 【执行脚本 - execute_script】
   使用 create_column_chart.ps1 脚本创建柱状图：
   - 数据范围：A1:B6
   - 图表标题：Monthly Sales Chart
   - 位置：(200, 50)
   - 大小：450x300

4. 【自定义代码 - execute_code】
   为图表添加数据标签，显示每个柱子的数值。

注意：当前已加载 skill_id=66666666 的 Excel Charting skill。
请逐步执行，每完成一步都告诉我结果。
```

---

## 验证检查清单

### 功能验证
- [ ] `execute_code` - AI 能生成并执行自定义代码
- [ ] `read_file` - AI 能读取 skill 中的参考文件
- [ ] `execute_script` - AI 能调用预写脚本并传递参数
- [ ] 混合使用 - AI 能在同一任务中使用多种 action

### 日志验证
- [ ] 看到 `tool_call` 事件，name 为 `execute_code`
- [ ] 看到 `tool_call` 事件，name 为 `read_file`
- [ ] 看到 `tool_call` 事件，name 为 `execute_script`
- [ ] `execute_script` 的 args 包含 `skill_id`, `script_path`, `parameters`

### 结果验证
- [ ] Excel 中数据正确填充
- [ ] 图表正确创建
- [ ] 图表标题、位置、大小符合要求
- [ ] 数据标签正确显示

### 错误处理
- [ ] 脚本不存在时返回明确错误
- [ ] AI 能够回退到其他方式（如 execute_code）

---

## 故障排查

### 问题 1: AI 没有使用 execute_script

**可能原因**:
- Prompt 中没有明确提到使用脚本
- AI 不知道有预写脚本可用

**解决方法**:
- 在 Prompt 中明确说明：`使用 create_column_chart.ps1 脚本`
- 或先让 AI 读取 SKILL.md 了解可用脚本

### 问题 2: execute_script 返回错误

**检查项**:
1. 确认 skill_id 正确（默认 66666666）
2. 确认脚本路径正确（scripts/xxx.ps1）
3. 查看 Local Engine 日志：
   - Skills base directory 是否正确
   - 脚本文件是否存在

### 问题 3: 参数传递错误

**检查**:
- 查看 tool_call 的 args.parameters
- 确认参数名称拼写正确（DataRange, ChartTitle 等）
- 确认参数类型正确（字符串用引号，数字不用）

### 问题 4: AI 总是用 execute_code

**原因**: AI 可能不知道有 execute_script 功能

**解决**:
- 明确告诉 AI：`当前已加载 skill_id=66666666，可以使用 execute_script`
- 或在 Prompt 中提示：`使用预写的脚本文件，而不是生成新代码`

---

## 性能对比

### execute_code vs execute_script

| 指标 | execute_code | execute_script |
|------|-------------|----------------|
| 网络传输 | ~10KB（代码全文） | ~1KB（参数） |
| 执行速度 | 创建临时文件 | 直接执行 |
| 代码质量 | AI 生成，可能有误 | 测试过的脚本 |
| 灵活性 | 高（任意逻辑） | 中（限脚本功能） |

---

## 测试报告模板

```markdown
# Excel Skills 功能测试报告

## 测试环境
- Excel 版本: [填写]
- Skills 路径: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666\
- 测试时间: [填写]

## 测试结果

### 1. execute_code
- 状态: [ ] 通过 / [ ] 失败
- 说明: [填写]

### 2. read_file
- 状态: [ ] 通过 / [ ] 失败
- 读取文件: scripts/chart_examples.py
- 说明: [填写]

### 3. execute_script
- 状态: [ ] 通过 / [ ] 失败
- 执行脚本: scripts/create_column_chart.ps1
- 参数: [填写]
- 说明: [填写]

### 4. 混合使用
- 状态: [ ] 通过 / [ ] 失败
- 说明: [填写]

## 发现的问题
[填写问题描述]

## 改进建议
[填写建议]
```

---

## 快速开始

**最简单的测试 Prompt**:

```
请在 Excel 中使用 create_column_chart.ps1 脚本创建一个柱状图。
数据范围是 A1:B6，图表标题为 "Test Chart"。

注意：skill_id=66666666 已加载。
```

预期：AI 使用 `execute_script` 直接调用脚本，无需生成代码。
