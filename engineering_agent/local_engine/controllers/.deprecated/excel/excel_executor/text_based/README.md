# Text-Based Excel Executor

基于文本的Excel智能编辑模块 - 通过自然语言指令自动生成并执行Excel COM操作代码。

## 📋 概述

与现有的基于截图Vision的方法不同，这个模块：
- ✅ 读取Excel的**文本内容**而非截图
- ✅ **逐Sheet处理**，精确控制上下文长度
- ✅ 根据用户指令**动态生成COM代码**
- ✅ 支持**任意Excel操作**，不限于固定模板
- ✅ 生成**PowerShell或Python**代码

## 🏗️ 架构

```
text_based_executor/
├── excel_reader.py          # Excel文本内容提取器
├── context_manager.py       # 上下文管理和智能分片
├── instruction_parser.py    # 用户指令解析器
├── com_code_generator.py    # COM代码生成器
├── sheet_processor.py       # 单Sheet处理主控制器（主入口）
├── templates/               # Prompt模板
│   ├── analysis_template.md
│   └── codegen_template.md
├── test_basic.py            # 基本测试
├── example_usage.py         # 使用示例
└── README.md                # 本文档
```

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install openpyxl tiktoken
```

### 2. 基本使用

```python
from pathlib import Path
from sheet_processor import SheetProcessor
from llm.load_api_key import load_api_keys

# 创建处理器
processor = SheetProcessor(
    workspace_dir=Path("./output"),
    max_context_tokens=8000
)

# 加载API密钥
api_keys = load_api_keys()

# 处理Sheet
result = processor.process_sheet(
    excel_path="D:/data/example.xlsx",
    sheet_name="Sheet1",
    user_instruction="将B列所有大于100的值标红，并在C列添加备注'超标'",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=api_keys,
    execute_immediately=False  # 先生成代码，不立即执行
)

# 查看结果
if result.success:
    print(f"代码已保存: {result.code_file_path}")
else:
    print(f"失败: {result.error}")
```

### 3. 运行示例

```bash
# 运行基本测试
python test_basic.py

# 运行使用示例
python example_usage.py
```

## 📖 核心模块说明

### ExcelTextReader
读取Excel内容为结构化文本。

```python
from excel_reader import ExcelTextReader

with ExcelTextReader("example.xlsx") as reader:
    # 列出所有Sheet
    sheets = reader.list_sheets()

    # 读取Sheet内容
    content = reader.read_sheet_content(
        sheet_name="Sheet1",
        include_formulas=True,  # 包含公式
        max_rows=100            # 限制行数
    )

    print(content.dimensions)  # {"rows": 100, "cols": 20}
    print(content.data)        # List[CellData]
```

### ContextManager
管理上下文，智能分片和压缩。

```python
from context_manager import ContextManager

manager = ContextManager(max_tokens=8000)

# 分片（如果内容过大）
chunks = manager.split_sheet_content(sheet_content, strategy="auto")

# 压缩内容
compressed = manager.compress_content(chunk.data, sheet_content)
```

### InstructionParser
解析用户的自然语言指令。

```python
from instruction_parser import InstructionParser

parser = InstructionParser()

operation_intent = parser.parse_instruction(
    user_instruction="将B列大于100的值标红",
    sheet_context=compressed_context,
    llm_model="gpt-5.1",
    api_keys=api_keys
)

# 返回结构化的操作意图JSON
print(operation_intent["intent"])
print(operation_intent["operations"])
```

### COMCodeGenerator
生成Excel COM操作代码。

```python
from com_code_generator import COMCodeGenerator

generator = COMCodeGenerator()

code = generator.generate_com_code(
    operation_intent=operation_intent,
    excel_path="D:/example.xlsx",
    sheet_name="Sheet1",
    sheet_dimensions={"rows": 100, "cols": 10},
    language="PowerShell",  # 或 "Python"
    llm_model="gpt-5.1",
    api_keys=api_keys
)

# 得到完整的PowerShell/Python代码
print(code)
```

### SheetProcessor
主控制器，编排整个流程。

```python
from sheet_processor import SheetProcessor

processor = SheetProcessor()

result = processor.process_sheet(
    excel_path="example.xlsx",
    sheet_name="Sheet1",
    user_instruction="你的指令",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=api_keys,
    execute_immediately=False  # 是否立即执行
)
```

## 💡 使用场景

### 场景1：条件格式化
```python
user_instruction = """
将B列所有大于100的单元格字体设置为红色，
并在C列对应位置添加备注"超标"
"""
```

### 场景2：批量添加公式
```python
user_instruction = """
在D列添加公式 D = B * C
在E列添加累计求和 E = SUM($D$2:D当前行)
从第2行开始填充到最后一行
"""
```

### 场景3：数据清理
```python
user_instruction = """
删除B列中的空行
将C列的日期格式统一为 YYYY-MM-DD
去除D列中的前后空格
"""
```

### 场景4：多条件操作
```python
user_instruction = """
根据B列的值应用不同格式:
- 值 > 100: 背景色绿色，备注"优秀"
- 值 50-100: 背景色黄色，备注"良好"
- 值 < 50: 背景色红色，备注"需改进"
```

### 场景5：批量处理多个Sheet
```python
sheets = ["销售数据", "财务报表", "库存明细"]
for sheet_name in sheets:
    result = processor.process_sheet(
        excel_path=excel_path,
        sheet_name=sheet_name,
        user_instruction="将表头设置为粗体并居中",
        ...
    )
```

## ⚙️ 配置参数

### SheetProcessor 参数

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `workspace_dir` | Path | `./output` | 工作区目录，保存生成的代码 |
| `max_context_tokens` | int | `8000` | 单个上下文的最大token数 |

### process_sheet 参数

| 参数 | 类型 | 必需 | 说明 |
|------|------|------|------|
| `excel_path` | str/Path | ✓ | Excel文件路径 |
| `sheet_name` | str | ✓ | Sheet名称 |
| `user_instruction` | str | ✓ | 用户的自然语言指令 |
| `language` | str | | 代码语言（PowerShell/Python），默认PowerShell |
| `llm_model` | str | | LLM模型，默认gpt-5.1 |
| `api_keys` | dict | | API密钥 |
| `execute_immediately` | bool | | 是否立即执行，默认False |
| `max_rows` | int | | 最大读取行数，None=全部 |
| `max_cols` | int | | 最大读取列数，None=全部 |

## 🔍 处理流程

```
1. 读取Sheet内容
   ↓
2. 上下文管理（分片+压缩）
   ↓
3. 解析用户指令（LLM → 操作意图JSON）
   ↓
4. 生成COM代码（LLM → PowerShell/Python）
   ↓
5. 保存代码到文件
   ↓
6. (可选) 执行代码
```

## 🛡️ 安全性

- ✅ 代码安全性验证（检测危险操作）
- ✅ 只操作指定的Excel文件
- ✅ 不关闭Excel，保持可见状态
- ✅ 默认不立即执行，先生成代码供审查
- ✅ 执行前可人工review代码

## 📊 与现有实现对比

| 维度 | Vision-based（现有） | Text-based（新方案） |
|------|---------------------|---------------------|
| **输入方式** | Excel截图 | Excel文本内容 |
| **处理粒度** | 整个Excel | 单个Sheet |
| **上下文控制** | 图片尺寸限制 | 精确token控制 |
| **操作灵活性** | 固定模板 | 动态生成任意COM代码 |
| **适用场景** | 特定工程计算 | 通用Excel编辑 |
| **Token消耗** | 图片tokens较高 | 文本tokens较低 |

## 🧪 测试

运行测试套件：

```bash
python test_basic.py
```

测试包括：
1. ✓ Excel读取器
2. ✓ 上下文管理器
3. ✓ 指令解析器（需要LLM）
4. ✓ 代码生成器（需要LLM）
5. ✓ Sheet处理器（完整流程，需要LLM）

## 📝 注意事项

1. **API密钥**：需要配置LLM API密钥（通过 `llm/load_api_key.py`）
2. **Excel格式**：目前仅支持 `.xlsx` 格式
3. **Excel状态**：建议Excel文件已打开（COM会连接到已打开的实例）
4. **上下文限制**：超大Sheet会自动分片，MVP版本只处理第一个分片
5. **立即执行**：设置 `execute_immediately=True` 会直接修改Excel，请谨慎使用

## 🔮 未来扩展

### Phase 2 计划
- [ ] 处理多分片内容
- [ ] 增量更新（只处理变化部分）
- [ ] 代码优化和去重
- [ ] 更智能的压缩算法
- [ ] 支持`.xls`格式

### Phase 3 计划
- [ ] 交互式调试（生成→执行→验证→修正）
- [ ] 操作历史记录和回滚
- [ ] UI界面集成
- [ ] 支持更多编程语言（VBA、JavaScript）

## 📄 许可证

MIT License

## 👥 贡献

欢迎提交Issue和Pull Request！

---

**最后更新**: 2025-11-30
