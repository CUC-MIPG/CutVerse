"""
Word COM Code Generator
Word COM 代码生成器

根据操作意图生成 Word COM 操作代码（PowerShell 或 Python）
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
            return '$word = New-Object -ComObject Word.Application', {}

        def run_llm_streaming(*args, **kwargs):
            yield '$word = New-Object -ComObject Word.Application'


class WordCOMCodeGenerator:
    """Word COM 代码生成器"""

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
        file_path: str,
        language: str = "PowerShell",
        llm_model: str = "gpt-5.1",
        api_keys: Optional[dict] = None,
        streaming_callback=None
    ) -> str:
        """
        生成 Word COM 代码

        Args:
            operation_intent: 操作意图JSON
            file_path: Word 文档路径
            language: 代码语言（PowerShell 或 Python）
            llm_model: LLM模型名称
            api_keys: API密钥
            streaming_callback: 流式回调函数

        Returns:
            生成的代码字符串

        Raises:
            RuntimeError: LLM调用失败
            ValueError: 代码提取失败
        """
        print(f"\n{'=' * 60}")
        print("Word COM 代码生成 - Code Generation")
        print(f"{'=' * 60}")

        # 验证语言
        if language not in ["PowerShell", "Python"]:
            raise ValueError(f"不支持的语言: {language}，必须是 PowerShell 或 Python")

        # 构建prompt
        prompt = self._build_codegen_prompt(
            operation_intent=operation_intent,
            file_path=file_path,
            language=language
        )

        print(f"文档路径: {file_path}")
        print(f"目标语言: {language}")
        print(f"操作意图: {operation_intent.get('intent', 'N/A')}")
        print(f"调用LLM模型: {llm_model}")

        # 调用LLM
        try:
            messages = [{"content": prompt}]
            system_prompt = f"""You are a Word COM automation expert. Generate complete, executable {language} code based on the operation intent.

CRITICAL REQUIREMENTS:
- Use ONLY English and ASCII characters in the code
- NO Chinese characters in strings, comments, variables, or error messages
- All user-facing messages must be in English
- Use Word COM API correctly (1-indexed, proper method names)

Output ONLY the code without additional explanations."""

            # 使用流式版本（如果提供了 callback）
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
            if self._validate_code_safety(code, file_path):
                print(f"[OK] 代码安全性验证通过")
            else:
                print(f"[WARNING] 代码可能包含不安全的操作")

            return code

        except ValueError as e:
            print(f"[FAIL] 代码提取失败")
            print(f"原始响应:\n{response_text}")
            raise ValueError(f"无法从LLM响应中提取代码: {str(e)}\n原始响应:\n{response_text}")

    def _build_codegen_prompt(
        self,
        operation_intent: Dict[str, Any],
        file_path: str,
        language: str
    ) -> str:
        """
        构建代码生成prompt

        Args:
            operation_intent: 操作意图
            file_path: 文档路径
            language: 代码语言

        Returns:
            完整的prompt
        """
        # 将操作意图转换为格式化的JSON字符串
        intent_json = json.dumps(operation_intent, indent=2, ensure_ascii=False)

        # 替换模板中的占位符
        prompt = self.codegen_template.replace("{file_path}", file_path)
        prompt = prompt.replace("{operation_intent}", intent_json)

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
            if "$word" in text or "Word.Application" in text:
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
            if "import" in text or "def " in text:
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

    def _validate_code_safety(self, code: str, file_path: str) -> bool:
        """
        验证代码的安全性

        检查代码是否包含危险操作

        Args:
            code: 生成的代码
            file_path: 允许操作的Word文件路径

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

        # 检查是否只操作指定的Word文件
        # (这个检查比较宽松，只是提示)
        file_path_normalized = Path(file_path).as_posix().lower()
        if file_path_normalized not in code_lower:
            print(f"  提示: 代码中未明确包含Word文件路径")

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
            # 常见消息
            "操作完成": "Operation completed",
            "操作成功": "Operation successful",
            "操作失败": "Operation failed",
            "错误": "Error",
            "警告": "Warning",
            "成功": "Success",
            "失败": "Failed",
            "未找到": "not found",
            "文档": "document",
            "段落": "paragraph",
            "表格": "table",
            "页眉": "header",
            "页脚": "footer",
            # 常见操作
            "设置": "set",
            "修改": "modify",
            "添加": "add",
            "删除": "delete",
            "查找": "find",
            "替换": "replace",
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
