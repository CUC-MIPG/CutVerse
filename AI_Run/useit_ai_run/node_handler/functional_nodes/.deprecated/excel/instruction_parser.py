"""
Instruction Parser
用户指令解析器

负责解析用户的自然语言指令，提取操作意图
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
            return {"choices": [{"message": {"content": '{"operation_type": "data_analysis", "target_range": "A:F", "parameters": {}}'}}]}
        
        def run_llm_streaming(*args, **kwargs):
            yield {"choices": [{"delta": {"content": '{"operation_type": "data_analysis"}'}}]}


class InstructionParser:
    """用户指令解析器"""

    def __init__(self, template_dir: Optional[Path] = None):
        """
        初始化解析器

        Args:
            template_dir: 模板目录路径（默认使用当前目录下的templates）
        """
        if template_dir is None:
            template_dir = Path(__file__).parent / "templates"

        self.template_dir = Path(template_dir)
        self.analysis_template_path = self.template_dir / "analysis_template.md"

        if not self.analysis_template_path.exists():
            raise FileNotFoundError(f"分析模板不存在: {self.analysis_template_path}")

        # 加载模板
        self.analysis_template = self.analysis_template_path.read_text(encoding="utf-8")

    def parse_instruction(
        self,
        user_instruction: str,
        sheet_context: str,
        llm_model: str = "gpt-5.2",
        api_keys: Optional[dict] = None,
        streaming_callback = None
    ) -> Dict[str, Any]:
        """
        解析用户指令

        Args:
            user_instruction: 用户的自然语言指令
            sheet_context: Sheet内容的压缩文本
            llm_model: LLM模型名称
            api_keys: API密钥

        Returns:
            操作意图的JSON字典，格式如下:
            {
                "intent": "操作意图描述",
                "operations": [
                    {
                        "type": "操作类型",
                        "target": "目标描述",
                        "target_cells": "单元格范围",
                        "params": {...},
                        "description": "详细说明"
                    }
                ],
                "constraints": ["约束1", "约束2"],
                "execution_order": "sequential | parallel",
                "notes": "注意事项"
            }

        Raises:
            ValueError: LLM返回的JSON格式错误
        """
        print(f"\n{'=' * 60}")
        print("指令解析 - Instruction Parsing")
        print(f"{'=' * 60}")

        # 构建prompt
        prompt = self._build_analysis_prompt(user_instruction, sheet_context)

        print(f"用户指令: {user_instruction}")
        print(f"Sheet上下文长度: {len(sheet_context)} 字符")
        print(f"调用LLM模型: {llm_model}")

        # 调用LLM（使用流式版本）
        try:
            messages = [{"content": prompt}]
            system_prompt = "你是一个Excel自动化专家，负责分析Sheet内容并理解用户指令，输出结构化的操作意图JSON。"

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

        # 解析JSON
        try:
            operation_intent = self._extract_json(response_text)
            print(f"[OK] 操作意图解析成功")
            print(f"  意图: {operation_intent.get('intent', 'N/A')}")
            print(f"  操作数量: {len(operation_intent.get('operations', []))}")

            return operation_intent

        except (json.JSONDecodeError, ValueError) as e:
            print(f"[FAIL] JSON解析失败")
            print(f"原始响应:\n{response_text}")
            raise ValueError(f"LLM返回的JSON格式错误: {str(e)}\n原始响应:\n{response_text}")

    def _build_analysis_prompt(self, user_instruction: str, sheet_context: str) -> str:
        """
        构建分析prompt

        Args:
            user_instruction: 用户指令
            sheet_context: Sheet上下文

        Returns:
            完整的prompt
        """
        # 替换模板中的占位符
        prompt = self.analysis_template.replace("{sheet_content}", sheet_context)
        prompt = prompt.replace("{user_instruction}", user_instruction)

        return prompt

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        从LLM响应中提取JSON

        支持以下格式:
        1. 纯JSON对象
        2. ```json ... ``` 包裹的JSON
        3. ``` ... ``` 包裹的JSON

        Args:
            text: LLM的原始响应

        Returns:
            解析后的JSON字典

        Raises:
            ValueError: JSON提取或解析失败
        """
        text = text.strip()

        # 尝试提取markdown代码块中的JSON
        code_block_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
        match = re.search(code_block_pattern, text, re.DOTALL)

        if match:
            json_str = match.group(1).strip()
        else:
            # 如果没有代码块，尝试直接解析整个文本
            # 查找第一个 { 到最后一个 }
            first_brace = text.find('{')
            last_brace = text.rfind('}')

            if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
                json_str = text[first_brace:last_brace + 1]
            else:
                json_str = text

        # 解析JSON
        try:
            data = json.loads(json_str)
            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON解析失败: {e}\n提取的JSON:\n{json_str}")

    def validate_operation_intent(self, operation_intent: Dict[str, Any]) -> bool:
        """
        验证操作意图的结构是否正确

        Args:
            operation_intent: 操作意图字典

        Returns:
            是否有效

        Raises:
            ValueError: 结构不正确时抛出异常
        """
        # 检查必需字段
        required_fields = ["intent", "operations"]
        for field in required_fields:
            if field not in operation_intent:
                raise ValueError(f"操作意图缺少必需字段: {field}")

        # 检查operations是否为列表
        if not isinstance(operation_intent["operations"], list):
            raise ValueError("operations字段必须是列表")

        # 检查每个operation的结构
        for i, op in enumerate(operation_intent["operations"]):
            if not isinstance(op, dict):
                raise ValueError(f"operation[{i}]必须是字典")

            op_required_fields = ["type", "target", "params"]
            for field in op_required_fields:
                if field not in op:
                    raise ValueError(f"operation[{i}]缺少必需字段: {field}")

        return True


def demo_usage():
    """使用示例"""
    from .context_manager import ContextManager
    from .excel_reader import ExcelTextReader

    # 示例文件路径
    excel_path = Path(__file__).parent.parent / "test_space" / "test.xlsx"
    if not excel_path.exists():
        print(f"示例文件不存在: {excel_path}")
        return

    # 1. 读取Sheet内容
    print("===== 1. 读取Sheet内容 =====")
    with ExcelTextReader(excel_path) as reader:
        sheets = reader.list_sheets()
        if not sheets:
            print("Excel文件没有Sheet")
            return

        sheet_content = reader.read_sheet_content(sheets[0], max_rows=20)

    # 2. 压缩上下文
    print("\n===== 2. 压缩上下文 =====")
    context_manager = ContextManager(max_tokens=4000)
    compressed_context = context_manager.compress_content(
        sheet_content.data,
        sheet_content
    )
    print(f"压缩后的上下文:\n{compressed_context[:500]}...\n")

    # 3. 解析指令
    print("===== 3. 解析用户指令 =====")
    parser = InstructionParser()

    user_instruction = "将B列所有大于100的值标红，并在C列添加备注'超标'"

    # 获取API密钥
    from llm.load_api_key import load_api_keys
    api_keys = load_api_keys()

    try:
        operation_intent = parser.parse_instruction(
            user_instruction=user_instruction,
            sheet_context=compressed_context,
            llm_model="gpt-5.2",
            api_keys=api_keys
        )

        print("\n===== 解析结果 =====")
        print(json.dumps(operation_intent, indent=2, ensure_ascii=False))

        # 验证结构
        parser.validate_operation_intent(operation_intent)
        print("\n[OK] 操作意图结构验证通过")

    except Exception as e:
        print(f"\n[FAIL] 解析失败: {e}")


if __name__ == "__main__":
    demo_usage()
