"""
COM Code Generator
COM代码生成器

根据操作意图生成Excel COM操作代码（PowerShell或Python）
"""

import sys
import json
import re
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from .core.llm.run_llm import run_llm, run_llm_streaming
except ImportError:
    try:
        from core.llm.run_llm import run_llm, run_llm_streaming
    except ImportError:
        # 如果都导入失败，定义占位符函数
        def run_llm(*args, **kwargs):
            return {"choices": [{"message": {"content": '$excel = New-Object -ComObject Excel.Application\n$workbook = $excel.Workbooks.Open("placeholder.xlsx")\n$excel.Quit()'}}]}
        
        def run_llm_streaming(*args, **kwargs):
            yield {"choices": [{"delta": {"content": '$excel = New-Object'}}]}


class COMCodeGenerator:
    """COM代码生成器"""

    def __init__(self, template_dir: Optional[Path] = None):
        """
        初始化代码生成器

        Args:
            template_dir: 模板目录路径（默认使用当前目录下的templates）
        """
        if template_dir is None:
            template_dir = Path(__file__).parent / "templates"

        self.template_dir = Path(template_dir)
        self.codegen_template_path = self.template_dir / "codegen_template.md"

        if not self.codegen_template_path.exists():
            raise FileNotFoundError(f"代码生成模板不存在: {self.codegen_template_path}")

        # 加载模板
        self.codegen_template = self.codegen_template_path.read_text(encoding="utf-8")

    def generate_com_code(
        self,
        operation_intent: Dict[str, Any],
        excel_path: str,
        sheet_name: str,
        sheet_dimensions: Dict[str, int],
        language: str = "PowerShell",
        llm_model: str = "gpt-5.2",
        api_keys: Optional[dict] = None,
        table_range: Optional[str] = None,
        streaming_callback = None
    ) -> str:
        """
        生成COM代码

        Args:
            operation_intent: 操作意图JSON
            excel_path: Excel文件路径
            sheet_name: Sheet名称
            sheet_dimensions: Sheet维度 {"rows": 100, "cols": 20}
            language: 代码语言（PowerShell 或 Python）
            llm_model: LLM模型名称
            api_keys: API密钥
            table_range: 表格范围限制（如"1:360", "A:F", "A1:F360"）

        Returns:
            生成的代码字符串

        Raises:
            RuntimeError: LLM调用失败
            ValueError: 代码提取失败
        """
        print(f"\n{'=' * 60}")
        print("COM代码生成 - Code Generation")
        print(f"{'=' * 60}")

        # 验证语言
        if language not in ["PowerShell", "Python"]:
            raise ValueError(f"不支持的语言: {language}，必须是 PowerShell 或 Python")

        # 构建prompt
        prompt = self._build_codegen_prompt(
            operation_intent=operation_intent,
            excel_path=excel_path,
            sheet_name=sheet_name,
            sheet_dimensions=sheet_dimensions,
            language=language,
            table_range=table_range
        )

        print(f"Excel路径: {excel_path}")
        print(f"Sheet名称: {sheet_name}")
        print(f"维度: {sheet_dimensions}")
        if table_range:
            print(f"表格范围: {table_range}")
        print(f"目标语言: {language}")
        print(f"操作意图: {operation_intent.get('intent', 'N/A')}")
        print(f"调用LLM模型: {llm_model}")

        # 调用LLM（使用流式版本）
        try:
            messages = [{"content": prompt}]
            system_prompt = f"""You are an Excel COM automation expert. Generate complete, executable {language} code based on the operation intent.

CRITICAL REQUIREMENTS:
- Use ONLY English and ASCII characters in the code
- NO Chinese characters in strings, comments, variables, or error messages
- For column headers, use English variable names or transliterate to English
- All user-facing messages must be in English

Output ONLY the code without additional explanations."""

            # 🔥 使用流式版本（如果提供了 callback）
            if streaming_callback:
                response_text, token_usage = run_llm_streaming(
                    messages=messages,
                    system=system_prompt,
                    llm=llm_model,
                    max_tokens=4096,
                    temperature=0,
                    api_keys=api_keys,
                    streaming_callback=streaming_callback
                )
            else:
                response_text, token_usage = run_llm(
                    messages=messages,
                    system=system_prompt,
                    llm=llm_model,
                    max_tokens=4096,
                    temperature=0,
                    api_keys=api_keys
                )

            print(f"[OK] LLM响应接收成功")
            print(f"Token使用: {token_usage}")

        except Exception as e:
            raise RuntimeError(f"LLM调用失败: {str(e)}")

        # 提取代码
        try:
            code = self._extract_code(response_text, language)
            print(f"[OK] 代码提取成功")
            print(f"  代码行数: {len(code.splitlines())}")

            # 验证代码中是否包含中文字符
            if not self._validate_no_chinese(code):
                print(f"[ERROR] 代码包含中文字符，将尝试清理")
                code = self._remove_chinese_from_code(code, language)
                if not self._validate_no_chinese(code):
                    raise ValueError("代码仍然包含中文字符，无法生成有效的脚本")
                print(f"[OK] 中文字符已清理")

            # 验证代码安全性
            if self._validate_code_safety(code, excel_path):
                print(f"[OK] 代码安全性验证通过")
            else:
                print(f"[WARNING] 代码可能包含不安全的操作")

            return code

        except ValueError as e:
            print(f"[FAIL] 代码提取失败")
            print(f"原始响应:\n{response_text}")
            raise ValueError(f"无法从LLM响应中提取代码: {str(e)}\n原始响应:\n{response_text}")

    def _generate_range_examples(self, table_range: str) -> str:
        """
        根据table_range类型生成相应的范围限制示例

        Args:
            table_range: 表格范围字符串

        Returns:
            格式化的范围示例代码
        """
        import re

        # 检测范围类型
        # Case 1: 行范围 "1:360"
        if re.match(r'^\d+:\d+$', table_range):
            parts = table_range.split(':')
            return f"""
## Range-Limited Operations

**IMPORTANT: Only process rows {table_range}**

```powershell
# Constrain operations to specified rows only
$startRow = {parts[0]}
$endRow = {parts[1]}
for ($r = $startRow; $r -le $endRow; $r++) {{
    # Your operations here
}}
```
"""

        # Case 2: 列范围 "A:F"
        elif re.match(r'^[A-Z]+:[A-Z]+$', table_range, re.IGNORECASE):
            from openpyxl.utils import column_index_from_string
            parts = table_range.upper().split(':')
            start_col = column_index_from_string(parts[0])
            end_col = column_index_from_string(parts[1])
            return f"""
## Range-Limited Operations

**IMPORTANT: Only process columns {table_range}**

```powershell
# Constrain operations to specified columns only
$startCol = {start_col}  # {parts[0]}
$endCol = {end_col}      # {parts[1]}
for ($r = 2; $r -le $sheet.UsedRange.Rows.Count; $r++) {{
    for ($c = $startCol; $c -le $endCol; $c++) {{
        # Your operations here
    }}
}}
```
"""

        # Case 3: 完整范围 "A1:F360"
        elif re.match(r'^[A-Z]+\d+:[A-Z]+\d+$', table_range, re.IGNORECASE):
            match = re.match(r'^([A-Z]+)(\d+):([A-Z]+)(\d+)$', table_range, re.IGNORECASE)
            if match:
                from openpyxl.utils import column_index_from_string
                start_col_letter, start_row, end_col_letter, end_row = match.groups()
                start_col = column_index_from_string(start_col_letter.upper())
                end_col = column_index_from_string(end_col_letter.upper())
                return f"""
## Range-Limited Operations

**IMPORTANT: Only process cell range {table_range}**

```powershell
# Constrain operations to specified cell range
$startRow = {start_row}; $endRow = {end_row}
$startCol = {start_col}; $endCol = {end_col}  # {start_col_letter}:{end_col_letter}
for ($r = $startRow; $r -le $endRow; $r++) {{
    for ($c = $startCol; $c -le $endCol; $c++) {{
        # Your operations here
    }}
}}

# Or use Range object directly:
$targetRange = $sheet.Range("{table_range}")
# $targetRange.Font.Color = 255  # Example: apply to entire range
```
"""

        # 未识别的格式，返回空
        return ""

    def _build_codegen_prompt(
        self,
        operation_intent: Dict[str, Any],
        excel_path: str,
        sheet_name: str,
        sheet_dimensions: Dict[str, int],
        language: str,
        table_range: Optional[str] = None
    ) -> str:
        """
        构建代码生成prompt

        Args:
            operation_intent: 操作意图
            excel_path: Excel路径
            sheet_name: Sheet名称
            sheet_dimensions: Sheet维度
            language: 代码语言
            table_range: 表格范围限制

        Returns:
            完整的prompt
        """
        # 将操作意图转换为格式化的JSON字符串
        intent_json = json.dumps(operation_intent, indent=2, ensure_ascii=False)

        # 格式化维度信息
        dimensions_str = f"{sheet_dimensions['rows']}行 x {sheet_dimensions['cols']}列"

        # 格式化范围信息和示例
        if table_range:
            range_str = f"{table_range} (仅处理此范围内的数据)"
            range_examples = self._generate_range_examples(table_range)
        else:
            range_str = "None (整个sheet)"
            range_examples = ""  # 没有范围限制时不需要示例

        # 替换模板中的占位符
        prompt = self.codegen_template.replace("{excel_path}", excel_path)
        prompt = prompt.replace("{sheet_name}", sheet_name)
        prompt = prompt.replace("{sheet_dimensions}", dimensions_str)
        prompt = prompt.replace("{table_range}", range_str)
        prompt = prompt.replace("{range_examples}", range_examples)
        prompt = prompt.replace("{operation_intent}", intent_json)
        prompt = prompt.replace("{language}", language)

        return prompt

    def _extract_code(self, text: str, language: str) -> str:
        """
        从LLM响应中提取代码

        Args:
            text: LLM的原始响应
            language: 代码语言

        Returns:
            提取的代码字符串

        Raises:
            ValueError: 代码提取失败
        """
        text = text.strip()

        # 确定代码块标记
        if language == "PowerShell":
            lang_markers = ["powershell", "ps1", ""]
        elif language == "Python":
            lang_markers = ["python", "py", ""]
        else:
            lang_markers = [""]

        # 尝试提取markdown代码块
        for marker in lang_markers:
            if marker:
                pattern = rf'```{marker}\s*\n(.*?)\n```'
            else:
                pattern = r'```\s*\n(.*?)\n```'

            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()

        # 如果没有找到代码块，尝试查找特定的代码特征
        if language == "PowerShell":
            # 查找 PowerShell 脚本特征
            if "$excel" in text or "Excel.Application" in text:
                # 尝试提取从第一个 # 或 $ 开始的内容
                lines = text.split('\n')
                code_lines = []
                in_code = False
                for line in lines:
                    if not in_code and (line.strip().startswith('#') or line.strip().startswith('$')):
                        in_code = True
                    if in_code:
                        code_lines.append(line)

                if code_lines:
                    return '\n'.join(code_lines).strip()

        elif language == "Python":
            # 查找 Python 代码特征
            if "import" in text or "def main" in text:
                # 尝试提取从第一个 import 或 def 开始的内容
                lines = text.split('\n')
                code_lines = []
                in_code = False
                for line in lines:
                    if not in_code and (line.strip().startswith('import') or
                                       line.strip().startswith('from') or
                                       line.strip().startswith('def') or
                                       line.strip().startswith('"""')):
                        in_code = True
                    if in_code:
                        code_lines.append(line)

                if code_lines:
                    return '\n'.join(code_lines).strip()

        # 如果所有方法都失败，返回原文本
        raise ValueError("无法从响应中提取代码")

    def _validate_code_safety(self, code: str, excel_path: str) -> bool:
        """
        验证代码的安全性

        检查代码是否包含危险操作

        Args:
            code: 生成的代码
            excel_path: 允许操作的Excel文件路径

        Returns:
            是否安全
        """
        code_lower = code.lower()

        # 危险操作黑名单
        dangerous_patterns = [
            r'\brm\s+-rf\b',
            r'\bformat\b.*\bc:\b',
            r'\bdel\b.*\/[sq]',
            r'\bremove-item\b.*-recurse.*-force',
            r'\bshutdown\b',
            r'\brestart-computer\b',
            r'\bstop-computer\b',
        ]

        for pattern in dangerous_patterns:
            if re.search(pattern, code_lower):
                print(f"  警告: 检测到危险模式: {pattern}")
                return False

        # 检查是否只操作指定的Excel文件
        # (这个检查比较宽松，只是提示)
        excel_path_normalized = Path(excel_path).as_posix().lower()
        if excel_path_normalized not in code_lower:
            print(f"  提示: 代码中未明确包含Excel文件路径")

        return True

    def _validate_no_chinese(self, code: str) -> bool:
        """
        验证代码中是否不包含中文字符

        Args:
            code: 代码字符串

        Returns:
            True if no Chinese characters, False otherwise
        """
        import re
        # 检测中文字符 (Unicode range: \u4e00-\u9fff)
        return not bool(re.search(r'[\u4e00-\u9fff]', code))

    def _remove_chinese_from_code(self, code: str, language: str) -> str:
        """
        清理代码中的中文字符

        Args:
            code: 原始代码
            language: 代码语言

        Returns:
            清理后的代码
        """
        import re

        # 通用映射表：中文 -> 英文
        replacements = {
            # 常见列名
            "里程/桩号": "Mileage",
            "桩号": "Staking",
            "流量Q设": "DesignFlow",
            "底宽": "BottomWidth",
            "渠深": "ChannelDepth",
            # 常见消息
            "操作完成成功": "Operation completed successfully",
            "操作成功": "Operation successful",
            "操作失败": "Operation failed",
            "未找到": "not found",
            "列": "column",
            "行": "row",
            "表头": "header",
            "工作表": "worksheet",
            "未在第": "Column not found in row ",
            "找到": "found",
        }

        # 先尝试精确替换
        for cn, en in replacements.items():
            code = code.replace(cn, en)

        # 如果还有中文，记录警告并尝试移除（激进策略）
        if re.search(r'[\u4e00-\u9fff]', code):
            print(f"[WARNING] Code still contains Chinese after replacement, removing remaining Chinese characters")
            # 替换剩余中文为空格（避免语法错误）
            code = re.sub(r'[\u4e00-\u9fff]+', ' ', code)

        return code


def demo_usage():
    """使用示例"""
    # 模拟一个操作意图
    operation_intent = {
        "intent": "对B列大于100的值设置红色字体",
        "operations": [
            {
                "type": "set_font_color",
                "target": "B列中值>100的单元格",
                "target_cells": "B2:B100",
                "params": {
                    "color": "red",
                    "condition": "value > 100"
                },
                "description": "遍历B列，找到所有大于100的单元格，将字体颜色设置为红色"
            }
        ],
        "constraints": [
            "只修改字体颜色，不改变单元格值",
            "保留原有的其他格式"
        ],
        "execution_order": "sequential",
        "notes": "需要先确定B列的最后一行"
    }

    # 创建代码生成器
    generator = COMCodeGenerator()

    # 获取API密钥
    from llm.load_api_key import load_api_keys
    api_keys = load_api_keys()

    # 生成PowerShell代码
    try:
        print("===== 生成PowerShell代码 =====")
        ps_code = generator.generate_com_code(
            operation_intent=operation_intent,
            excel_path=r"D:\test\example.xlsx",
            sheet_name="Sheet1",
            sheet_dimensions={"rows": 100, "cols": 10},
            language="PowerShell",
            llm_model="gpt-5.2",
            api_keys=api_keys
        )

        print("\n===== 生成的PowerShell代码 =====")
        print(ps_code)

    except Exception as e:
        print(f"\n[FAIL] 代码生成失败: {e}")


if __name__ == "__main__":
    demo_usage()
