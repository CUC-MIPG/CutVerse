# Excel Executor - Clean Version

**基于文本的Excel智能编辑模块** - 通过自然语言指令自动生成并执行Excel COM操作代码。

## 🚀 快速开始

### 安装依赖

```bash
pip install openpyxl tiktoken openai
```

### 基本使用

```python
from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

# 创建处理器
processor = SheetProcessor()

# 处理Excel Sheet
result = processor.process_sheet(
    excel_path="D:/data.xlsx",
    sheet_name="Sheet1",
    user_instruction="将B列所有大于100的值标红",
    language="PowerShell",
    llm_model="gpt-5.1",
    api_keys=load_api_keys()
)

if result.success:
    print(f"✓ 代码已生成: {result.code_file_path}")
```

## 📁 目录结构

```
excel_executor/
├── core/                      # 核心基础模块
│   ├── executor.py           # 代码执行引擎
│   ├── llm_client.py         # LLM客户端（简化版）
│   ├── llm/                  # 完整LLM模块
│   │   ├── run_llm.py
│   │   ├── load_api_key.py
│   │   └── llm_utils.py
│   └── __init__.py
├── text_based/               # 文本方式处理
│   ├── excel_reader.py       # Excel文本提取
│   ├── context_manager.py    # 上下文管理
│   ├── instruction_parser.py # 指令解析
│   ├── com_code_generator.py # COM代码生成
│   ├── sheet_processor.py    # 主控制器
│   ├── templates/            # Prompt模板
│   │   ├── analysis_template.md
│   │   └── codegen_template.md
│   ├── __init__.py
│   └── README.md             # 详细文档
├── examples/                 # 使用示例
│   ├── test_basic.py
│   └── example_usage.py
├── __init__.py
└── README.md                 # 本文档
```

## ✨ 核心特性

- ✅ **文本内容提取** - 读取Excel的文本内容而非截图
- ✅ **逐Sheet处理** - 精确控制上下文长度
- ✅ **智能分片** - 自动处理大型Sheet
- ✅ **动态代码生成** - 支持任意Excel COM操作
- ✅ **图表生成** - 支持创建各种类型的Excel图表(柱状图、折线图、饼图等)
- ✅ **安全执行** - 代码安全性验证
- ✅ **双语言支持** - PowerShell 和 Python

## 📖 使用示例

### 示例1：条件格式化

```python
processor.process_sheet(
    excel_path="data.xlsx",
    sheet_name="销售数据",
    user_instruction="将B列大于100的值标红，并在C列添加备注'超标'",
    language="PowerShell"
)
```

### 示例2：批量添加公式

```python
processor.process_sheet(
    excel_path="report.xlsx",
    sheet_name="财务报表",
    user_instruction="""
    在D列添加公式 D = B * C
    在E列添加累计求和 E = SUM($D$2:D当前行)
    从第2行开始填充到最后一行
    """,
    language="PowerShell"
)
```

### 示例3：生成图表

```python
processor.process_sheet(
    excel_path="sales.xlsx",
    sheet_name="数据分析",
    user_instruction="""
    使用A列和B列的数据(第2-10行)创建一个柱状图
    - 图表标题: "月度销售统计"
    - X轴: A列的月份
    - Y轴: B列的销售额
    - 将图表放置在E2单元格位置
    - 图表大小: 宽500像素,高300像素
    """,
    language="PowerShell"
)
```

### 示例4：多系列折线图

```python
processor.process_sheet(
    excel_path="trend.xlsx",
    sheet_name="趋势分析",
    user_instruction="""
    创建一个带标记的折线图,使用A1:D10范围的数据
    - 图表标题: "季度趋势对比"
    - X轴标题: "月份"
    - Y轴标题: "增长率(%)"
    - 在底部显示图例
    - 图表位置: F2单元格
    """,
    language="PowerShell"
)
```

### 示例5：运行完整示例

```bash
# 运行基本测试
python examples/test_basic.py

# 运行图表生成测试
python examples/test_chart_generation.py

# 运行交互式示例
python examples/example_usage.py
```

## 🔧 核心模块

### 1. SheetProcessor（主控制器）

```python
from excel_executor.text_based import SheetProcessor

processor = SheetProcessor(
    workspace_dir="./output",      # 工作目录
    max_context_tokens=8000        # 最大上下文token数
)

result = processor.process_sheet(
    excel_path="example.xlsx",      # Excel文件路径
    sheet_name="Sheet1",            # Sheet名称
    user_instruction="你的指令",    # 自然语言指令
    language="PowerShell",           # 代码语言
    llm_model="gpt-5.1",              # LLM模型
    api_keys=load_api_keys(),      # API密钥
    execute_immediately=False       # 是否立即执行
)
```

### 2. CodeExecutor（代码执行引擎）

```python
from excel_executor.core import CodeExecutor

executor = CodeExecutor(workspace_dir="./output")

result = executor.execute(
    code=powershell_code,
    language="PowerShell",
    timeout=60
)
```

### 3. ExcelTextReader（Excel读取）

```python
from excel_executor.text_based import ExcelTextReader

with ExcelTextReader("data.xlsx") as reader:
    sheets = reader.list_sheets()
    content = reader.read_sheet_content("Sheet1")
```

## 📝 配置

### API密钥配置

在项目根目录创建 `config/api_keys.json`:

```json
{
  "OPENAI_API_KEY": "your-api-key-here"
}
```

或者设置环境变量：

```bash
export OPENAI_API_KEY="your-api-key-here"
```

## 🛡️ 安全性

- ✅ 代码安全性验证（危险操作检测）
- ✅ 只操作指定Excel文件
- ✅ 默认不立即执行，先生成代码供审查
- ✅ 沙箱环境执行

## 📊 与旧版本对比

| 特性 | 旧版本（Vision） | 新版本（Text） |
|------|----------------|---------------|
| 输入方式 | Excel截图 | 文本内容 |
| 上下文控制 | 图片尺寸限制 | 精确token控制 |
| 操作灵活性 | 固定模板 | 动态生成 |
| 处理粒度 | 整个Excel | 单个Sheet |

## 📚 更多文档

- 详细使用说明：`text_based/README.md`
- 使用示例：`examples/`
- API文档：查看各模块的docstring

## 🔗 相关链接

- OpenPyXL文档: https://openpyxl.readthedocs.io/
- OpenAI API: https://platform.openai.com/docs/

---

**版本**: 1.0.0-clean
**最后更新**: 2025-11-30
