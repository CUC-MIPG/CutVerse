"""
Text-based Excel Executor
基于文本的Excel智能编辑模块

这个模块提供基于文本内容的Excel处理能力，与现有的基于截图Vision的方法不同：
- 读取Excel的文本内容而非截图
- 逐Sheet处理，精确控制上下文长度
- 根据用户指令动态生成COM代码
- 支持任意Excel操作，不限于固定模板

主要组件:
- ExcelTextReader: Excel文本内容提取器
- ContextManager: 上下文管理和智能分片
- InstructionParser: 用户指令解析器
- COMCodeGenerator: COM代码生成器
- SheetProcessor: 单Sheet处理主控制器
"""

__version__ = "1.0.0"

from .excel_reader import ExcelTextReader
from .context_manager import ContextManager
from .instruction_parser import InstructionParser
from .com_code_generator import COMCodeGenerator
from .sheet_processor import SheetProcessor

__all__ = [
    "ExcelTextReader",
    "ContextManager",
    "InstructionParser",
    "COMCodeGenerator",
    "SheetProcessor",
]
