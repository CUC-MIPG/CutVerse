"""
Sheet Processor
单Sheet处理主控制器

编排整个处理流程：
1. 读取Sheet内容
2. 管理上下文
3. 解析用户指令
4. 生成COM代码
5. (可选) 执行代码
"""

import sys
import time
from pathlib import Path
from typing import Union, Optional, Dict, Any, Callable
from dataclasses import dataclass

from .excel_reader import ExcelTextReader
from .context_manager import ContextManager
from .instruction_parser import InstructionParser
from .com_code_generator import COMCodeGenerator
try:
    from ..core import CodeExecutor
except Exception:
    from controllers.excel.excel_executor.core import CodeExecutor

# LangChain callback for streaming
try:
    from langchain_core.callbacks import BaseCallbackHandler
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseCallbackHandler = object  # Fallback


@dataclass
class ProcessResult:
    """处理结果"""
    success: bool
    sheet_name: str
    user_instruction: str
    operation_intent: Optional[Dict[str, Any]]
    generated_code: Optional[str]
    code_file_path: Optional[str]
    execution_result: Optional[Dict[str, Any]]
    chunks_processed: int
    total_tokens_used: Dict[str, int]
    processing_time: float
    error: Optional[str] = None


class SheetProcessorStreamingCallback(BaseCallbackHandler):
    """LangChain Streaming Callback for SheetProcessor"""

    def __init__(self, progress_callback: Optional[Callable], step_name: str):
        """
        初始化流式回调

        Args:
            progress_callback: 进度回调函数
            step_name: 步骤名称（如"解析指令"、"生成代码"）
        """
        super().__init__()
        self.progress_callback = progress_callback
        self.step_name = step_name
        self.accumulated_text = ""

    def on_llm_start(self, serialized, prompts, **kwargs):
        """LLM 开始生成时"""
        if self.progress_callback:
            self.progress_callback({
                "type": "excel_step",
                "step": self.step_name,
                "status": "running",
                "message": f"🔄 正在{self.step_name}..."
            })

    def on_llm_new_token(self, token: str, **kwargs):
        """接收到新的 token 时"""
        self.accumulated_text += token
        if self.progress_callback:
            self.progress_callback({
                "type": "excel_llm_thinking",
                "step": self.step_name,
                "token": token,
                "accumulated_text": self.accumulated_text
            })

    def on_llm_end(self, response, **kwargs):
        """LLM 生成结束时"""
        if self.progress_callback:
            self.progress_callback({
                "type": "excel_step",
                "step": self.step_name,
                "status": "completed",
                "message": f"✅ {self.step_name}完成"
            })
        self.accumulated_text = ""  # 重置

    def on_llm_error(self, error, **kwargs):
        """LLM 生成出错时"""
        if self.progress_callback:
            self.progress_callback({
                "type": "excel_step",
                "step": self.step_name,
                "status": "error",
                "message": f"❌ {self.step_name}失败: {str(error)}"
            })
        self.accumulated_text = ""  # 重置


class SheetProcessor:
    """单Sheet处理器"""

    def __init__(
        self,
        workspace_dir: Optional[Path] = None,
        max_context_tokens: int = 8000,
        progress_callback: Optional[Callable[[dict], None]] = None
    ):
        """
        初始化处理器

        Args:
            workspace_dir: 工作区目录（用于保存生成的代码）
            max_context_tokens: 单个上下文的最大token数
            progress_callback: 进度回调函数，用于流式输出进度信息
        """
        if workspace_dir is None:
            workspace_dir = Path(__file__).parent / "output"

        self.workspace_dir = Path(workspace_dir)
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.progress_callback = progress_callback

        # 初始化各个组件
        self.context_manager = ContextManager(max_tokens=max_context_tokens)
        self.instruction_parser = InstructionParser()
        self.code_generator = COMCodeGenerator()
        self.code_executor = CodeExecutor(workspace_dir=self.workspace_dir)

    def _emit_progress(self, step: str, status: str, message: str):
        """发送进度事件

        Args:
            step: 步骤标识符
            status: 状态 ("running" | "completed" | "error")
            message: 显示消息
        """
        if self.progress_callback:
            self.progress_callback({
                "type": "excel_step",
                "step": step,
                "status": status,
                "message": message
            })

    def process_sheet(
        self,
        excel_path: Union[str, Path],
        sheet_name: str,
        user_instruction: str,
        language: str = "PowerShell",
        llm_model: str = "gpt-5.1",
        api_keys: Optional[dict] = None,
        execute_immediately: bool = False,
        max_rows: Optional[int] = None,
        max_cols: Optional[int] = None,
        table_range: Optional[str] = None
    ) -> ProcessResult:
        """
        处理单个Sheet

        Args:
            excel_path: Excel文件路径
            sheet_name: Sheet名称
            user_instruction: 用户指令
            language: 代码语言（PowerShell 或 Python）
            llm_model: LLM模型名称
            api_keys: API密钥
            execute_immediately: 是否立即执行生成的代码
            max_rows: 最大读取行数（None=全部）
            max_cols: 最大读取列数（None=全部）
            table_range: 表格范围（如"1:360", "A:F", "A1:F360"），None=整个sheet

        Returns:
            ProcessResult对象
        """
        start_time = time.time()
        excel_path = Path(excel_path).absolute()

        print(f"\n{'=' * 80}")
        print(f"开始处理Sheet: {sheet_name}")
        print(f"{'=' * 80}")
        print(f"Excel文件: {excel_path}")
        print(f"用户指令: {user_instruction}")
        print(f"目标语言: {language}")
        print(f"LLM模型: {llm_model}")
        print(f"{'=' * 80}\n")

        total_tokens = {"analysis": 0, "codegen": 0}

        try:
            # Step 1: 读取Sheet内容
            print(f"{'=' * 60}")
            print("Step 1: 读取Sheet内容")
            print(f"{'=' * 60}")

            self._emit_progress("read_sheet", "running", "🔄 正在读取 Excel 内容...")

            with ExcelTextReader(excel_path) as reader:
                # 验证Sheet存在
                available_sheets = reader.list_sheets()
                if sheet_name not in available_sheets:
                    self._emit_progress("read_sheet", "error", f"❌ Sheet '{sheet_name}' 不存在")
                    return ProcessResult(
                        success=False,
                        sheet_name=sheet_name,
                        user_instruction=user_instruction,
                        operation_intent=None,
                        generated_code=None,
                        code_file_path=None,
                        execution_result=None,
                        chunks_processed=0,
                        total_tokens_used=total_tokens,
                        processing_time=time.time() - start_time,
                        error=f"Sheet '{sheet_name}' 不存在。可用的Sheet: {available_sheets}"
                    )

                # 读取Sheet内容
                sheet_content = reader.read_sheet_content(
                    sheet_name=sheet_name,
                    include_formulas=True,
                    include_formats=False,
                    max_rows=max_rows,
                    max_cols=max_cols,
                    table_range=table_range
                )

            print(f"[OK] Sheet内容读取完成")
            print(f"  维度: {sheet_content.dimensions['rows']}行 x {sheet_content.dimensions['cols']}列")
            print(f"  单元格数量: {len(sheet_content.data)}")

            self._emit_progress(
                "read_sheet",
                "completed",
                f"✅ 读取完成 ({sheet_content.dimensions['rows']}行)"
            )

            # Step 2: 上下文管理和分片
            print(f"\n{'=' * 60}")
            print("Step 2: 上下文管理")
            print(f"{'=' * 60}")

            self._emit_progress("context_mgmt", "running", "🔄 正在处理上下文...")

            chunks = self.context_manager.split_sheet_content(
                sheet_content=sheet_content,
                strategy="auto"
            )

            print(f"[OK] 上下文分片完成")
            print(f"  分片数量: {len(chunks)}")

            # 如果有多个分片，目前只处理第一个分片（MVP版本）
            if len(chunks) > 1:
                print(f"  [WARNING] Sheet内容较大，已分为{len(chunks)}个分片")
                print(f"  当前MVP版本只处理第一个分片")

            # 使用第一个分片
            chunk = chunks[0]
            compressed_context = self.context_manager.compress_content(
                chunk.data,
                sheet_content
            )

            print(f"  使用分片: {chunk.range_description}")
            print(f"  估算Token: {chunk.estimated_tokens}")

            self._emit_progress(
                "context_mgmt",
                "completed",
                f"✅ 分片完成 ({len(chunks)}个)"
            )

            # Step 3: 解析用户指令
            print(f"\n{'=' * 60}")
            print("Step 3: 解析用户指令")
            print(f"{'=' * 60}")

            # 🔥 创建 streaming callback（如果 LangChain 可用）
            parse_callback = None
            if LANGCHAIN_AVAILABLE and self.progress_callback:
                parse_callback = SheetProcessorStreamingCallback(
                    self.progress_callback,
                    step_name="parse_instruction"
                )

            operation_intent = self.instruction_parser.parse_instruction(
                user_instruction=user_instruction,
                sheet_context=compressed_context,
                llm_model=llm_model,
                api_keys=api_keys,
                streaming_callback=parse_callback  # 🔥 传递 callback
            )

            # 验证操作意图
            self.instruction_parser.validate_operation_intent(operation_intent)

            print(f"[OK] 指令解析完成")
            print(f"  操作意图: {operation_intent['intent']}")
            print(f"  操作数量: {len(operation_intent['operations'])}")

            # Step 4: 生成COM代码
            print(f"\n{'=' * 60}")
            print("Step 4: 生成COM代码")
            print(f"{'=' * 60}")

            # 🔥 创建 streaming callback（如果 LangChain 可用）
            codegen_callback = None
            if LANGCHAIN_AVAILABLE and self.progress_callback:
                codegen_callback = SheetProcessorStreamingCallback(
                    self.progress_callback,
                    step_name="think_operation"
                )

            generated_code = self.code_generator.generate_com_code(
                operation_intent=operation_intent,
                excel_path=str(excel_path),
                sheet_name=sheet_name,
                sheet_dimensions=sheet_content.dimensions,
                language=language,
                llm_model=llm_model,
                api_keys=api_keys,
                table_range=table_range,
                streaming_callback=codegen_callback  # 🔥 传递 callback
            )

            print(f"[OK] COM代码生成完成")

            # 保存代码到文件
            code_file_path = self._save_code(
                code=generated_code,
                language=language,
                sheet_name=sheet_name
            )

            print(f"[OK] 代码已保存: {code_file_path}")

            # 注意：StreamingCallback 已经发送了完成事件

            # Step 5: (可选) 执行代码
            execution_result = None
            if execute_immediately:
                print(f"\n{'=' * 60}")
                print("Step 5: 执行代码")
                print(f"{'=' * 60}")

                self._emit_progress("execute_operation", "running", "🔄 正在执行操作")

                exec_result = self.code_executor.execute(
                    code=generated_code,
                    language=language,
                    timeout=120
                )

                execution_result = {
                    "success": exec_result.success,
                    "output": exec_result.output,
                    "error": exec_result.error,
                    "execution_time": exec_result.execution_time
                }

                if exec_result.success:
                    print(f"[OK] 代码执行成功")
                    print(f"  执行时间: {exec_result.execution_time}秒")
                    if exec_result.output:
                        print(f"  输出:\n{exec_result.output}")

                    self._emit_progress(
                        "execute_operation",
                        "completed",
                        "✅ 执行成功"
                    )
                else:
                    print(f"[FAIL] 代码执行失败")
                    print(f"  错误: {exec_result.error}")

                    self._emit_progress(
                        "execute_operation",
                        "error",
                        f"❌ 执行失败: {exec_result.error}"
                    )

            # 处理完成
            processing_time = time.time() - start_time

            print(f"\n{'=' * 80}")
            print(f"[OK] Sheet处理完成")
            print(f"{'=' * 80}")
            print(f"总耗时: {processing_time:.2f}秒")
            print(f"代码文件: {code_file_path}")
            print(f"{'=' * 80}\n")

            return ProcessResult(
                success=True,
                sheet_name=sheet_name,
                user_instruction=user_instruction,
                operation_intent=operation_intent,
                generated_code=generated_code,
                code_file_path=str(code_file_path),
                execution_result=execution_result,
                chunks_processed=len(chunks),
                total_tokens_used=total_tokens,
                processing_time=processing_time
            )

        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = f"处理失败: {str(e)}"

            print(f"\n{'=' * 80}")
            print(f"[FAIL] {error_msg}")
            print(f"{'=' * 80}\n")

            self._emit_progress("error", "error", f"❌ {error_msg}")

            return ProcessResult(
                success=False,
                sheet_name=sheet_name,
                user_instruction=user_instruction,
                operation_intent=None,
                generated_code=None,
                code_file_path=None,
                execution_result=None,
                chunks_processed=0,
                total_tokens_used=total_tokens,
                processing_time=processing_time,
                error=error_msg
            )

    def _save_code(
        self,
        code: str,
        language: str,
        sheet_name: str
    ) -> Path:
        """
        保存代码到文件

        Args:
            code: 代码内容
            language: 代码语言
            sheet_name: Sheet名称

        Returns:
            保存的文件路径
        """
        # 生成文件名
        ext = "ps1" if language == "PowerShell" else "py"
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        safe_sheet_name = "".join(c for c in sheet_name if c.isalnum() or c in "._- ")
        filename = f"{safe_sheet_name}_{timestamp}.{ext}"

        # 保存文件
        code_file = self.workspace_dir / filename
        encoding = 'utf-8-sig' if language == "PowerShell" else 'utf-8'
        code_file.write_text(code, encoding=encoding)

        return code_file


def demo_usage():
    """使用示例"""
    from llm.load_api_key import load_api_keys

    # 配置
    excel_path = Path(__file__).parent.parent / "test_space" / "test.xlsx"
    if not excel_path.exists():
        print(f"示例文件不存在: {excel_path}")
        print("请创建测试文件或修改路径")
        return

    # 创建处理器
    processor = SheetProcessor(
        workspace_dir=Path(__file__).parent / "output",
        max_context_tokens=8000
    )

    # 获取API密钥
    api_keys = load_api_keys()

    # 用户指令
    user_instruction = "将B列所有大于100的值标红，并在C列添加备注'超标'"

    # 处理Sheet
    result = processor.process_sheet(
        excel_path=excel_path,
        sheet_name="Sheet1",  # 根据实际Sheet名称修改
        user_instruction=user_instruction,
        language="PowerShell",
        llm_model="gpt-5.1",
        api_keys=api_keys,
        execute_immediately=False,  # 先不执行，只生成代码
        max_rows=100  # 限制行数用于测试
    )

    # 显示结果
    print("\n" + "=" * 80)
    print("处理结果")
    print("=" * 80)

    if result.success:
        print(f"[OK] 处理成功")
        print(f"  Sheet: {result.sheet_name}")
        print(f"  指令: {result.user_instruction}")
        print(f"  操作意图: {result.operation_intent['intent']}")
        print(f"  代码文件: {result.code_file_path}")
        print(f"  处理时间: {result.processing_time:.2f}秒")

        if result.execution_result:
            print(f"\n执行结果:")
            print(f"  成功: {result.execution_result['success']}")
            if result.execution_result['success']:
                print(f"  输出: {result.execution_result['output']}")
            else:
                print(f"  错误: {result.execution_result['error']}")
    else:
        print(f"[FAIL] 处理失败")
        print(f"  错误: {result.error}")

    print("=" * 80)


if __name__ == "__main__":
    demo_usage()
