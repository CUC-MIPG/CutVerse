# Excel操作模式说明

Excel Executor支持多种操作模式，满足不同场景需求。

## 📋 三种操作模式对比

| 特性 | COM模式（默认） | 后台COM模式 | OpenPyXL模式 |
|------|---------------|------------|-------------|
| **是否打开Excel** | ✓ 可见窗口 | ✓ 不可见 | ✗ 不使用Excel |
| **是否需要Excel** | 需要安装 | 需要安装 | 不需要 |
| **操作可见性** | 可以看到操作过程 | 后台运行 | 后台运行 |
| **操作完成后** | Excel保持打开 | 自动关闭 | 文件关闭 |
| **功能完整性** | ✓✓✓ 完整 | ✓✓✓ 完整 | ✓✓ 基础功能 |
| **复杂操作** | ✓ 支持 | ✓ 支持 | ✗ 部分支持 |
| **跨平台** | ✗ 仅Windows | ✗ 仅Windows | ✓ 全平台 |
| **性能** | 中等 | 快 | 最快 |
| **适用场景** | 交互式操作 | 批量处理 | 简单自动化 |

---

## 模式1: COM模式（默认）👁️

**特点**: Excel窗口可见，可以看到操作过程

### 工作流程

```
1. 分析Excel内容（openpyxl读取，不打开Excel）
   ↓
2. 生成COM代码
   ↓
3. 执行代码时:
   - 尝试连接已打开的Excel ✓
   - 如果没有则创建新Excel实例 ✓
   - Excel窗口可见 👁️
   - 执行操作
   - 保存工作簿 💾
   - Excel保持打开 🔓
```

### 代码示例

```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

processor = SheetProcessor()

result = processor.process_sheet(
    excel_path="data.xlsx",
    sheet_name="Sheet1",
    user_instruction="将B列大于100的值标红",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys(),
    execute_immediately=True  # 立即执行
)
```

### 生成的PowerShell代码关键部分

```powershell
# 连接到Excel
$excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
# 如果没有打开的Excel，创建新实例
if (!$excel) {
    $excel = New-Object -ComObject Excel.Application
    $excel.Visible = $true  # ← 窗口可见
}

# ... 执行操作 ...

$workbook.Save()
# 注意: 不关闭Excel，保持打开状态
```

### 优点
- ✅ 可以看到操作过程（适合调试）
- ✅ 支持所有Excel功能
- ✅ 可以手动干预或检查结果

### 缺点
- ❌ Excel窗口会弹出
- ❌ 需要用户手动关闭Excel
- ❌ 不适合批量自动化

### 适用场景
- 🔧 开发和调试
- 📊 需要查看操作过程
- 🎓 学习和演示

---

## 模式2: 后台COM模式 🔇

**特点**: 使用Excel COM但窗口不可见，操作完成后自动关闭

### 工作流程

```
1. 分析Excel内容（openpyxl读取）
   ↓
2. 生成COM代码
   ↓
3. 修改代码为后台模式
   ↓
4. 执行代码时:
   - 创建Excel实例（不可见）🔇
   - 执行操作
   - 保存并关闭 💾🔒
   - 自动清理COM对象
```

### 代码示例

```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys
from pathlib import Path

processor = SheetProcessor()

# 生成代码
result = processor.process_sheet(
    excel_path="data.xlsx",
    sheet_name="Sheet1",
    user_instruction="将B列大于100的值标红",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys(),
    execute_immediately=False
)

# 修改为后台模式
if result.success:
    code = result.generated_code

    # 修改1: 设置不可见
    code = code.replace(
        '$excel.Visible = $true',
        '$excel.Visible = $false'
    )

    # 修改2: 添加自动关闭
    code += '''
# 关闭Excel
$workbook.Close($true)
$excel.Quit()
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($workbook) | Out-Null
[System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null
'''

    # 保存并执行
    Path("background.ps1").write_text(code, encoding='utf-8-sig')
```

### 或使用示例脚本

```bash
python excel_executor/examples/background_mode_example.py
```

### 优点
- ✅ 完全后台运行
- ✅ 自动关闭，无需手动干预
- ✅ 支持所有Excel功能
- ✅ 适合批量处理

### 缺点
- ❌ 看不到操作过程
- ❌ 仍需要安装Excel
- ❌ 仅Windows平台

### 适用场景
- 🤖 自动化任务
- 📦 批量处理
- ⏰ 定时任务

---

## 模式3: OpenPyXL模式 📦

**特点**: 完全不使用Excel COM，直接用Python库修改文件

### 工作流程

```
1. 使用openpyxl打开文件（不启动Excel）
   ↓
2. 直接修改Excel数据结构
   ↓
3. 保存文件
   ↓
完成（全程未启动Excel应用）
```

### 代码示例

```python
import openpyxl
from openpyxl.styles import Font

# 打开文件（不启动Excel）
wb = openpyxl.load_workbook("data.xlsx")
ws = wb.active

# 直接修改
red_font = Font(color="FF0000")
for row in range(2, ws.max_row + 1):
    cell = ws[f'B{row}']
    if cell.value and cell.value > 100:
        cell.font = red_font

# 保存
wb.save("modified_data.xlsx")
```

### 或使用示例脚本

```bash
python excel_executor/examples/openpyxl_mode_example.py
```

### 优点
- ✅ 不需要安装Excel
- ✅ 跨平台（Windows/Mac/Linux）
- ✅ 速度最快
- ✅ 完全后台运行
- ✅ 无GUI依赖

### 缺点
- ❌ 功能有限（不支持复杂Excel功能）
- ❌ 不支持宏、VBA
- ❌ 不支持某些高级格式
- ❌ 当前版本未集成LLM生成（需手写代码）

### 适用场景
- 🐧 Linux服务器
- 🍎 Mac环境
- 🚀 高性能批处理
- 📊 简单数据操作

---

## 🎯 如何选择模式？

### 场景1: 开发和调试
**推荐**: COM模式（默认）
- 可以看到操作过程
- 便于发现问题

### 场景2: 生产环境批量处理
**推荐**: 后台COM模式
- 全自动
- 无GUI干扰
- 支持复杂操作

### 场景3: Linux服务器或Mac
**推荐**: OpenPyXL模式
- 不依赖Windows
- 不需要Excel软件

### 场景4: 简单数据操作
**推荐**: OpenPyXL模式
- 最快速度
- 最小依赖

---

## 🔧 配置建议

### 推荐配置（灵活切换）

创建配置文件 `config.py`:

```python
# Excel操作模式配置
EXCEL_MODE = "com"  # 可选: "com", "background", "openpyxl"

# COM模式配置
COM_VISIBLE = True  # False = 后台模式
COM_AUTO_CLOSE = False  # True = 自动关闭

# OpenPyXL配置
OPENPYXL_BACKUP = True  # 是否备份原文件
```

然后根据配置动态选择模式。

---

## 📝 总结

| 如果你需要... | 使用模式 |
|-------------|---------|
| 看到操作过程 | COM模式（默认）|
| 批量自动化 | 后台COM模式 |
| 跨平台运行 | OpenPyXL模式 |
| 最快速度 | OpenPyXL模式 |
| 复杂Excel功能 | COM模式 |
| 服务器环境 | OpenPyXL模式 |

**当前默认**: COM模式（窗口可见）

**建议**: 开发时用COM模式，生产环境用后台COM模式或OpenPyXL模式。
