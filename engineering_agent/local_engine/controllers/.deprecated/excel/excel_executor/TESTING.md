# Excel Executor - 测试指南

处理 D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\preliminary_engineering_calculations\test_space\Final_test_1.xlsx文件的Sheet2， 处理从1到235行的表格。  
干渠 [0-7300) 采用矩形断面，设计流量 3m3/s，加大流量 3.75m3/s.渠底宽 1.7m，渠深 1.6m，全断面采用钢筋混凝土衬砌，衬砌厚度为 15cm，渠顶超高 0.48m，岸顶宽度为 2m。
干渠 [7300,13283] 段采用梯形断面,设计流量 3m/s,加大流量 3.75m3/s。渠底宽 1m，渠深 1.5m，内外边坡均为 1:1.5，全断面采用混凝土衬砌，衬砌厚度为 15cm，渠顶超高 0.45~0.65m，岸顶宽度为2m。
请根据上面的文本，帮我填写流量Q设, 以及底宽，渠深。


处理 D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\preliminary_engineering_calculations\test_space\Final_test_1.xlsx文件的Sheet2， 处理从1到235行的表格。 
帮我填写上口宽度 其公式是底宽 + 边坡系数*渠深

请对 D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\preliminary_engineering_calculations\test_space\Final_test_1.xlsx 进行试算，调整参数直到 E 列的值在 -0.5 到 2.0 之间. 比降小于0.007




数据选取：

X轴： 桩号（建议将 K0+000 转换为纯数字距离，如 0, 50, 100）。

Y轴（系列）： 选取三列数据 —— 地面高程、渠底高程、设计水位。

图表类型： 折线图 (Line Chart)。



------------

请对 D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\preliminary_engineering_calculations\test_space\test.xlsx 进行试算，调整参数直到 J 列的值在 -0.5 到 2.0 之间

## 🔧 环境准备

### 1. 安装依赖

```bash
cd D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\excel_executor

# 安装Python依赖
pip install openpyxl tiktoken openai
```

### 2. 配置API密钥

在项目根目录创建配置文件：

**方式A: 使用配置文件（推荐）**

创建 `D:\develop\New_Start\engineering_agent\local_engine\config\api_keys.json`:

```json
{
  "OPENAI_API_KEY": "your-api-key-here"
}
```

**方式B: 使用环境变量**

```bash
# Windows PowerShell
$env:OPENAI_API_KEY="your-api-key-here"

# Windows CMD
set OPENAI_API_KEY=your-api-key-here

# Linux/Mac
export OPENAI_API_KEY="your-api-key-here"
```

### 3. 准备测试Excel文件

创建测试文件 `test_data.xlsx`，包含以下数据：

| A (姓名) | B (销售额) | C (备注) |
|---------|-----------|---------|
| 张三    | 120       |         |
| 李四    | 95        |         |
| 王五    | 150       |         |
| 赵六    | 88        |         |
| 孙七    | 200       |         |

保存为: `D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\test_data.xlsx`

---

## 🚀 运行测试

### 测试1: 快速验证（推荐首先运行）

创建测试脚本 `quick_test.py`:

```python
import sys
from pathlib import Path

# 添加模块路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

def quick_test():
    """快速测试"""
    print("=" * 60)
    print("Excel Executor - 快速测试")
    print("=" * 60)

    # 1. 测试API密钥加载
    print("\n[1/4] 测试API密钥加载...")
    api_keys = load_api_keys()

    if api_keys.get('OPENAI_API_KEY'):
        print("✓ API密钥加载成功")
    else:
        print("✗ API密钥未找到")
        print("请配置 config/api_keys.json 或设置环境变量")
        return False

    # 2. 测试Excel文件读取
    print("\n[2/4] 测试Excel文件读取...")
    from excel_executor.text_based.excel_reader import ExcelTextReader

    excel_path = Path(__file__).parent.parent.parent.parent / "test_data.xlsx"

    if not excel_path.exists():
        print(f"✗ 测试文件不存在: {excel_path}")
        print("请创建测试文件（参考TESTING.md）")
        return False

    try:
        with ExcelTextReader(excel_path) as reader:
            sheets = reader.list_sheets()
            print(f"✓ Excel读取成功，Sheet列表: {sheets}")
    except Exception as e:
        print(f"✗ Excel读取失败: {e}")
        return False

    # 3. 测试模块导入
    print("\n[3/4] 测试模块导入...")
    try:
        from excel_executor.core import CodeExecutor
        from excel_executor.text_based import (
            ExcelTextReader,
            ContextManager,
            InstructionParser,
            COMCodeGenerator,
            SheetProcessor
        )
        print("✓ 所有模块导入成功")
    except Exception as e:
        print(f"✗ 模块导入失败: {e}")
        return False

    # 4. 测试基本功能
    print("\n[4/4] 测试基本功能...")
    try:
        processor = SheetProcessor()
        print("✓ SheetProcessor创建成功")

        # 测试上下文管理
        manager = ContextManager(max_tokens=1000)
        print("✓ ContextManager创建成功")

        print("\n" + "=" * 60)
        print("✓ 快速测试通过！")
        print("=" * 60)
        return True

    except Exception as e:
        print(f"✗ 功能测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = quick_test()
    sys.exit(0 if success else 1)
```

运行：

```bash
cd D:\develop\New_Start\engineering_agent\local_engine\controllers\excel
python quick_test.py
```

### 测试2: 完整功能测试

```bash
# 运行完整测试套件
cd D:\develop\New_Start\engineering_agent\local_engine\controllers\excel\excel_executor

python examples/test_basic.py
```

### 测试3: 交互式测试

```bash
# 运行交互式示例
python examples/basic_usage.py
```

按提示输入：
- Excel文件路径
- Sheet名称
- 操作指令（例如："将B列大于100的值标红"）

### 测试4: 实际使用测试

创建 `real_test.py`:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from excel_executor.text_based import SheetProcessor
from excel_executor.core import load_api_keys

def main():
    # 配置
    excel_path = Path(__file__).parent.parent.parent.parent / "test_data.xlsx"

    # 创建处理器
    processor = SheetProcessor(
        workspace_dir=Path("./test_output")
    )

    # 加载API密钥
    api_keys = load_api_keys()

    # 测试用例1: 条件格式化
    print("\n" + "=" * 80)
    print("测试用例1: 条件格式化")
    print("=" * 80)

    result = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet1",
        user_instruction="将B列所有大于100的值的单元格，字体颜色设置为红色",
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False
    )

    if result.success:
        print(f"\n✓ 测试用例1通过")
        print(f"代码已生成: {result.code_file_path}")
        print(f"处理时间: {result.processing_time:.2f}秒")
    else:
        print(f"\n✗ 测试用例1失败: {result.error}")

    # 测试用例2: 添加备注
    print("\n" + "=" * 80)
    print("测试用例2: 添加备注")
    print("=" * 80)

    result2 = processor.process_sheet(
        excel_path=str(excel_path),
        sheet_name="Sheet1",
        user_instruction="在C列对应B列大于100的行，添加文字'优秀'",
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False
    )

    if result2.success:
        print(f"\n✓ 测试用例2通过")
        print(f"代码已生成: {result2.code_file_path}")
    else:
        print(f"\n✗ 测试用例2失败: {result2.error}")

    print("\n" + "=" * 80)
    print("测试完成")
    print("=" * 80)

if __name__ == "__main__":
    main()
```

---

## 📋 测试检查清单

### ✅ 环境检查
- [ ] Python 3.8+ 已安装
- [ ] 依赖包已安装 (openpyxl, tiktoken, openai)
- [ ] API密钥已配置
- [ ] 测试Excel文件已准备

### ✅ 功能检查
- [ ] 模块可以正常导入
- [ ] Excel文件可以读取
- [ ] LLM可以正常调用
- [ ] 代码可以生成
- [ ] 生成的代码语法正确

### ✅ 输出检查
- [ ] 生成的PowerShell代码保存在 `test_output/` 目录
- [ ] 代码包含完整的Excel操作逻辑
- [ ] 无报错信息

---

## 🐛 常见问题排查

### 问题1: 模块导入失败

**错误信息:**
```
ModuleNotFoundError: No module named 'excel_executor'
```

**解决方法:**
```python
import sys
from pathlib import Path

# 添加正确的路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
```

### 问题2: API密钥未找到

**错误信息:**
```
Error: OPENAI_API_KEY not found
```

**解决方法:**
1. 检查配置文件路径是否正确
2. 检查环境变量是否设置
3. 使用绝对路径指定配置文件

### 问题3: Excel文件读取失败

**错误信息:**
```
FileNotFoundError: Excel文件不存在
```

**解决方法:**
1. 检查文件路径是否正确（使用绝对路径）
2. 确认文件格式为 `.xlsx`
3. 确认文件未被其他程序占用

### 问题4: LLM调用失败

**错误信息:**
```
Error calling LLM: ...
```

**解决方法:**
1. 检查API密钥是否有效
2. 检查网络连接
3. 检查API配额是否用尽
4. 尝试降低 `max_tokens` 参数

---

## 🎯 预期结果

### 成功的测试输出应该包括：

```
============================================================
Excel Executor - 快速测试
============================================================

[1/4] 测试API密钥加载...
✓ API密钥加载成功

[2/4] 测试Excel文件读取...
✓ Excel读取成功，Sheet列表: ['Sheet1']

[3/4] 测试模块导入...
✓ 所有模块导入成功

[4/4] 测试基本功能...
✓ SheetProcessor创建成功
✓ ContextManager创建成功

============================================================
✓ 快速测试通过！
============================================================
```

### 生成的代码文件应该包括：

- 完整的PowerShell脚本
- Excel COM操作代码
- 错误处理逻辑
- 中文注释说明

---

## 📞 需要帮助？

如果测试遇到问题：

1. 查看详细错误信息
2. 检查上述常见问题
3. 查看模块文档: `README.md`
4. 查看代码注释

---

**测试愉快！** 🎉
