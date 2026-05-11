"""
Word CUA Handler - CUA 工作流程专用的 Word 节点处理器

实现完整的 CUA 事件流：cua_start -> cua_delta (planning) -> cua_update (actor) -> cua_end
支持 Word 专用的 metadata 结构和两阶段执行模式 (planning -> execution)
"""

from __future__ import annotations

import asyncio
import re
import uuid
from logging import Logger
from typing import Any, AsyncGenerator, Dict, List, Optional

from useit_ai_run.utils.logger_utils import LoggerUtils
from useit_ai_run.request_manager import request_manager

from .context import DocumentSnapshot, document_snapshot_from_dict
from .main import PlanningRequest, PlanningResult, plan_word_document

logger = LoggerUtils(component_name="WordCUAHandler")


class WordCUAHandler:
    """Word CUA 事件流处理器"""

    def __init__(self):
        self.planning_cache: Dict[str, PlanningResult] = {}

    async def word_cua_node_inference_streaming(
        self,
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],
        current_node_type: str,
        task_id: str,
        query: str,
        action_history: List[Dict],
        log_folder: str,
        history_md: str,
        uia_data: Optional[Dict] = None,
        screenshot_path: Optional[str] = None,
        planner_model: str = "gpt-5.1",
        planner_api_keys: Optional[Dict] = None,
        action_type: str = "word",
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Word CUA 节点推理流程（异步生成器）

        支持四阶段执行：
        1. 参数规划阶段：分析用户指令，确定需要的参数
        2. 数据请求阶段：使用 cua_request 向前端请求 Word 数据
        3. 代码生成阶段：使用 Word 数据生成自动化脚本
        4. 代码执行阶段：发送代码到前端执行，等待结果
        """

        try:
            logger.logger.info(f"[WordCUAHandler] Starting Word CUA processing for node {active_node_id}")

            # 解析节点配置
            node_data = current_node_dict.get("data", {})
            # 获取 node 配置中预设的 instruction
            node_instruction = node_data.get("instruction", "")
            # query 是用户在调用 CUA 时的实际输入，如果为空则使用 node 配置中的 instruction
            if not query:
                query = node_instruction or node_data.get("description", "")

            language = node_data.get("language", "PowerShell")
            max_context_tokens = node_data.get("max_context_tokens", 8000)

            logger.logger.info(f"[WordCUAHandler] Query (user prompt): {query[:100] if query else 'Empty'}...")

            # 检查是否有执行结果（执行完成阶段）
            execution_result = current_node_state.get("execution_result")
            if execution_result is not None:
                async for event in self._handle_execution_result(
                    active_node_id, execution_result, current_node_dict
                ):
                    yield event
                return

            # ==================== 阶段 1: 参数规划 ====================
            file_path = None

            # Log parameter planning input
            if logger:
                logger.log_json(
                    {
                        "active_node_id": active_node_id,
                        "query": query,
                        "node_data": {
                            "file_path": node_data.get("file_path"),
                            "language": node_data.get("language"),
                            "max_context_tokens": node_data.get("max_context_tokens"),
                            "instruction": node_instruction,
                            "description": node_data.get("description")
                        }
                    },
                    "word_param_planning_input.json",
                    log_folder
                )

            async for event in self._handle_parameter_planning_phase(
                active_node_id=active_node_id,
                user_instruction=query,
                node_data=node_data
            ):
                # 检查是否是结果事件
                if isinstance(event, tuple) and event[0] == "RESULT":
                    _, _, file_path = event
                else:
                    yield event

            if not file_path:
                raise ValueError("无法确定 Word 文件路径")

            # Log parameter planning output
            if logger:
                logger.log_json(
                    {
                        "success": file_path is not None,
                        "file_path": file_path,
                        "is_active_document": file_path == "ACTIVE_DOCUMENT" if file_path else False
                    },
                    "word_param_planning_output.json",
                    log_folder
                )

            # ==================== 阶段 2: 数据请求 ====================
            document_snapshot = None

            async for event in self._handle_data_request_phase(
                active_node_id=active_node_id,
                file_path=file_path,
                max_context_tokens=max_context_tokens,
                logger=logger,
                log_folder=log_folder
            ):
                # 检查是否是结果事件
                if isinstance(event, tuple) and event[0] == "RESULT":
                    _, document_snapshot = event
                else:
                    yield event

            if not document_snapshot:
                raise ValueError("无法获取 Word 数据")

            # Log data request output
            if logger:
                logger.log_json(
                    {
                        "success": document_snapshot is not None,
                        "file_path": document_snapshot.file_path if document_snapshot else None,
                        "total_pages": document_snapshot.total_pages if document_snapshot else 0,
                        "total_paragraphs": document_snapshot.total_paragraphs if document_snapshot else 0,
                        "total_tables": len(document_snapshot.tables) if document_snapshot else 0,
                        "sample_paragraphs": [p.to_dict() for p in document_snapshot.paragraphs[:5]] if document_snapshot else []
                    },
                    "word_data_request_output.json",
                    log_folder
                )

            # ==================== 阶段 3: 代码生成 ====================
            cua_id = f"word_code_gen_{active_node_id}"

            # 3.1 开始代码生成
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": 3,
                "title": "生成 Word 自动化代码",
                "nodeId": active_node_id,
                "screenshotIndex": 0
            }

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"基于用户指令'{query}'和 Word 数据生成 {language} 脚本",
                "kind": "planner"
            }

            # 3.2 创建 planning 请求
            planning_request = PlanningRequest(
                document_snapshot=document_snapshot,
                user_instruction=query,
                language=language,
                llm_model=planner_model,
                max_context_tokens=max_context_tokens
            )

            # Log planning request input
            if logger:
                logger.log_json(
                    {
                        "query": query,
                        "language": language,
                        "llm_model": planner_model,
                        "max_context_tokens": max_context_tokens,
                        "file_path": document_snapshot.file_path,
                        "total_paragraphs": document_snapshot.total_paragraphs
                    },
                    "word_code_gen_input.json",
                    log_folder
                )

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": "调用 LLM 生成脚本...",
                "kind": "planner"
            }

            # 3.3 异步执行 planning
            loop = asyncio.get_event_loop()
            planning_result = await loop.run_in_executor(
                None,
                lambda: plan_word_document(planning_request, api_keys=planner_api_keys)
            )

            # Log planning result output
            if logger:
                logger.log_json(
                    {
                        "success": planning_result.success,
                        "operation_intent": planning_result.operation_intent,
                        "generated_code": planning_result.generated_code,
                        "language": planning_result.language,
                        "warnings": planning_result.warnings,
                        "error": planning_result.error,
                        "token_usage": planning_result.token_usage
                    },
                    "word_code_gen_output.json",
                    log_folder
                )

            # 3.4 处理结果
            if not planning_result.success:
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": f"脚本生成失败: {planning_result.error}",
                    "kind": "planner"
                }

                yield {
                    "type": "cua_end",
                    "cuaId": cua_id,
                    "status": "error",
                    "title": "代码生成失败"
                }

                yield {
                    "type": "node_complete",
                    "content": {
                        "vlm_plan": {
                            "is_node_completed": False,
                            "Observation": f"Word 脚本生成失败: {planning_result.error}",
                            "Reasoning": "LLM 规划阶段出现错误",
                            "Action": "报告错误，需要检查输入参数",
                            "node_completion_summary": f"节点规划失败: {planning_result.error}",
                            "word_planning": planning_result.__dict__
                        }
                    }
                }
                return

            # 缓存 planning 结果
            self.planning_cache[active_node_id] = planning_result

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"脚本生成成功，共 {len((planning_result.generated_code or '').split(chr(10)))} 行代码",
                "kind": "planner"
            }

            if planning_result.warnings:
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": f"生成了 {len(planning_result.warnings)} 个警告: {', '.join(planning_result.warnings[:3])}",
                    "kind": "planner"
                }

            # 3.5 发送 cua_update（包含生成的代码）
            yield {
                "type": "cua_update",
                "cuaId": cua_id,
                "content": {
                    "type": "code",
                    "metadata": {
                        "tool_name": "word",
                        "config": {
                            "language": language.lower(),
                            "execution_mode": "local"
                        },
                        "execution": {
                            "code": planning_result.generated_code or "",
                            "timeout": 120,
                            "retry_count": 0,
                            "validation_rules": ["check_file_exists", "validate_output"]
                        },
                        "result": {
                            "status": "pending",
                            "output": "",
                            "generated_files": [],
                            "execution_time": 0,
                            "side_effects": []
                        }
                    }
                },
                "kind": "actor"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "completed",
                "title": "代码生成完成"
            }

            # ==================== 阶段 4: 代码执行 ====================
            exec_cua_id = f"word_execution_{active_node_id}"

            yield {
                "type": "cua_start",
                "cuaId": exec_cua_id,
                "step": 4,
                "title": "发送代码到前端执行",
                "nodeId": active_node_id,
                "screenshotIndex": 0
            }

            yield {
                "type": "cua_delta",
                "cuaId": exec_cua_id,
                "reasoning": "准备发送代码到前端执行器",
                "kind": "planner"
            }

            # 4.1 发送 tool_call 请求前端执行
            yield {
                "type": "tool_call",
                "content": {
                    "action": {
                        "type": "word_execute_code",
                        "payload": {
                            "generated_code": planning_result.generated_code,
                            "language": planning_result.language,
                            "file_path": document_snapshot.file_path,
                            "operation_intent": planning_result.operation_intent
                        }
                    }
                }
            }

            yield {
                "type": "cua_delta",
                "cuaId": exec_cua_id,
                "reasoning": "已发送代码到前端，等待执行结果",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": exec_cua_id,
                "status": "completed",
                "title": "代码已发送到前端"
            }

            # 4.2 节点暂时完成（等待执行结果）
            yield {
                "type": "node_complete",
                "content": {
                    "vlm_plan": {
                        "is_node_completed": False,  # 等待执行结果
                        "Observation": f"已生成并发送 {planning_result.language} 脚本到前端",
                        "Reasoning": f"分析了 Word 文档（{document_snapshot.total_paragraphs} 段落），生成了自动化脚本",
                        "Action": "等待前端执行器完成代码执行",
                        "node_completion_summary": "等待执行结果",
                        "token_usage": planning_result.token_usage,
                        "word_planning": {
                            "operation_intent": planning_result.operation_intent,
                            "generated_code": planning_result.generated_code,
                            "language": planning_result.language,
                            "warnings": planning_result.warnings,
                            "file_path": file_path
                        }
                    }
                }
            }

        except Exception as e:
            logger.logger.error(f"[WordCUAHandler] Error in word_cua_node_inference_streaming: {str(e)}", exc_info=True)

            # 错误时也要发送 cua_end 保证流程完整性
            yield {
                "type": "cua_end",
                "cuaId": f"word_{active_node_id}",
                "status": "error",
                "title": "Word 处理失败",
                "action": {"type": "error", "message": str(e)}
            }

            yield {
                "type": "node_complete",
                "content": {
                    "vlm_plan": {
                        "is_node_completed": False,
                        "Observation": f"Word 处理失败: {str(e)}",
                        "Reasoning": "发生异常错误，无法继续处理",
                        "Action": "报告错误，等待人工干预",
                        "node_completion_summary": f"节点执行失败: {str(e)}",
                        "word_planning": None
                    }
                }
            }

    async def _handle_parameter_planning_phase(
        self,
        active_node_id: str,
        user_instruction: str,
        node_data: Dict[str, Any]
    ) -> AsyncGenerator[tuple[str, str, str], None]:
        """
        阶段 1: 参数规划（使用 AI）

        目标：根据 node 配置和 query，调用 AI 分析并规划 cua_request 的参数

        Returns:
            ("RESULT", cua_id, file_path)
        """
        cua_id = f"word_param_plan_{active_node_id}"

        yield {
            "type": "cua_start",
            "cuaId": cua_id,
            "step": 1,
            "title": "AI 规划 Word 数据请求参数",
            "nodeId": active_node_id,
            "screenshotIndex": 0
        }

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"分析用户指令和 node 配置...",
            "kind": "planner"
        }

        # 简单规则提取（可以后续改用 AI）
        file_path = node_data.get("file_path")
        if not file_path:
            file_path = self._extract_file_path_from_instruction(user_instruction)
            if not file_path:
                file_path = "ACTIVE_DOCUMENT"

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"✓ 规划结果: file_path={file_path}",
            "kind": "planner"
        }

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed",
            "title": "参数规划完成"
        }

        # 返回规划好的参数
        yield ("RESULT", cua_id, file_path)

    async def _handle_data_request_phase(
        self,
        active_node_id: str,
        file_path: str,
        max_context_tokens: int,
        logger: Optional[Logger] = None,
        log_folder: Optional[str] = None
    ) -> AsyncGenerator[DocumentSnapshot, None]:
        """
        阶段 2: 数据请求

        使用 cua_request 向前端请求 Word 数据

        Returns:
            DocumentSnapshot 对象
        """
        cua_id = f"word_data_req_{active_node_id}"
        request_id = f"req_word_{uuid.uuid4().hex[:8]}"

        # 1. 开始数据请求阶段
        yield {
            "type": "cua_start",
            "cuaId": cua_id,
            "step": 2,
            "title": "请求 Word 数据",
            "nodeId": active_node_id,
            "screenshotIndex": 0
        }

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"准备请求 Word 文档快照：{file_path}",
            "kind": "planner"
        }

        # 2. 创建 Future（在 request_manager 中注册）
        request_manager.create_request(request_id)

        # 3. 发出 cua_request 事件
        cua_request = {
            "type": "cua_request",
            "cuaId": cua_id,
            "requestId": request_id,
            "requestType": "word_snapshot",
            "params": {
                "file_path": file_path,
                "include_tables": True,
                "include_styles": True,
                "max_paragraphs": self._calculate_max_paragraphs(max_context_tokens)
            },
            "timeout": 60,
            "description": f"获取 Word 文件 {file_path} 的文档数据"
        }

        yield cua_request
        if logger:
            logger.log_json(
                cua_request,
                "word_data_request_input.json",
                log_folder
            )

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "已发送数据请求，等待前端返回 Word 快照...",
            "kind": "planner"
        }

        # 4. 等待数据返回（阻塞）
        try:
            word_data = await request_manager.wait_for_response(request_id, timeout=60)

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"收到 Word 数据，文档: {word_data.get('file_path', 'Unknown')}",
                "kind": "planner"
            }

            # 5. 转换为 DocumentSnapshot 对象
            document_snapshot = document_snapshot_from_dict(word_data)

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"数据转换完成，段落数: {document_snapshot.total_paragraphs}, 表格数: {len(document_snapshot.tables)}",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "completed",
                "title": "Word 数据获取成功"
            }

            # 返回结果
            yield ("RESULT", document_snapshot)

        except asyncio.TimeoutError:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": "Word 数据请求超时，使用默认配置",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "title": "Word 数据获取超时"
            }

            # 返回默认 snapshot
            yield ("RESULT", self._create_default_snapshot(file_path))

        except Exception as e:
            logger.logger.error(f"[WordCUAHandler] Word 数据请求失败: {e}", exc_info=True)

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"Word 数据请求失败: {str(e)}，使用默认配置",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "title": f"Word 数据获取失败: {str(e)}"
            }

            # 返回默认 snapshot
            yield ("RESULT", self._create_default_snapshot(file_path))

    async def _handle_execution_result(
        self,
        active_node_id: str,
        execution_result: Dict[str, Any],
        current_node_dict: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """处理执行结果的 CUA 事件流（第二阶段）"""

        cua_id = f"word_execution_{active_node_id}"

        # 获取缓存的 planning 结果
        planning_result = self.planning_cache.get(active_node_id)

        execution_success = execution_result.get("success", False)
        execution_output = execution_result.get("output", "")
        execution_error = execution_result.get("error", "")
        generated_files = execution_result.get("generated_files", [])
        execution_time = execution_result.get("execution_time", 0)

        # 1. 开始执行结果处理
        yield {
            "type": "cua_start",
            "cuaId": cua_id,
            "step": 2,
            "title": "Word 脚本执行结果",
            "nodeId": active_node_id,
            "screenshotIndex": 0
        }

        # 2. 分析执行结果
        if execution_success:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"Word 脚本执行成功，耗时 {execution_time} 秒",
                "kind": "planner"
            }

            if generated_files:
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": f"生成了 {len(generated_files)} 个文件: {', '.join(generated_files)}",
                    "kind": "planner"
                }
        else:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"Word 脚本执行失败: {execution_error}",
                "kind": "planner"
            }

        # 3. 更新执行结果
        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": {
                "type": "code",
                "metadata": {
                    "tool_name": "word",
                    "result": {
                        "status": "success" if execution_success else "error",
                        "output": execution_output,
                        "generated_files": generated_files,
                        "execution_time": execution_time,
                        "side_effects": execution_result.get("side_effects", [])
                    }
                }
            },
            "kind": "actor"
        }

        # 4. CUA 步骤完成
        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed" if execution_success else "error",
            "title": "Word 执行完成" if execution_success else "Word 执行失败",
            "action": {
                "type": "word_execution",
                "files_generated": len(generated_files),
                "success": execution_success
            }
        }

        # 5. 最终节点完成
        yield {
            "type": "node_complete",
            "content": {
                "vlm_plan": {
                    "is_node_completed": True,
                    "Observation": f"Word 操作{'成功' if execution_success else '失败'}完成",
                    "Reasoning": "前端执行器已完成脚本执行并返回结果",
                    "Action": f"Word 自动化任务{'成功' if execution_success else '失败'}",
                    "node_completion_summary": f"节点执行完成，生成了 {len(generated_files)} 个文件" if execution_success else f"节点执行失败: {execution_error}",
                    "token_usage": planning_result.token_usage if planning_result else {},
                    "word_planning": {
                        "operation_intent": planning_result.operation_intent if planning_result else None,
                        "generated_code": planning_result.generated_code if planning_result else None,
                        "language": planning_result.language if planning_result else None,
                        "warnings": planning_result.warnings if planning_result else [],
                        "execution_result": execution_result
                    }
                }
            }
        }

        # 清理缓存
        self.planning_cache.pop(active_node_id, None)

    # ==================== 辅助方法 ====================

    def _calculate_max_paragraphs(self, max_context_tokens: int) -> int:
        """根据 token 限制计算最大段落数"""
        # 假设每段落平均 20 个 token
        return min(max_context_tokens // 20, 500)

    def _create_default_snapshot(self, file_path: str) -> DocumentSnapshot:
        """创建默认的空 DocumentSnapshot"""
        return DocumentSnapshot(
            file_path=file_path,
            total_pages=0,
            total_words=0,
            total_paragraphs=0,
            paragraphs=[],
            tables=[],
            sections=[],
            available_styles=[]
        )

    def _extract_file_path_from_instruction(self, instruction: str) -> Optional[str]:
        """从用户指令中提取文件路径"""
        # 匹配常见的文件路径模式
        path_patterns = [
            r'[A-Z]:\\[^\\/:*?"<>|\r\n]+\.docx?',  # Windows 路径
            r'/[^/:*?"<>|\r\n]+\.docx?',           # Unix 路径
        ]

        for pattern in path_patterns:
            match = re.search(pattern, instruction)
            if match:
                return match.group(0)

        return None


# 全局实例
_word_cua_handler: Optional[WordCUAHandler] = None


def get_word_cua_handler() -> WordCUAHandler:
    """获取全局 Word CUA handler 实例（单例）"""
    global _word_cua_handler
    if _word_cua_handler is None:
        _word_cua_handler = WordCUAHandler()
    return _word_cua_handler


# 便捷函数入口
async def word_cua_node_inference_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """Word CUA 节点推理入口函数"""
    handler = get_word_cua_handler()
    async for event in handler.word_cua_node_inference_streaming(**kwargs):
        yield event


# ==================== 新架构兼容接口 ====================

async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Word 节点处理主函数（新架构统一接口）

    这是符合新架构规范的入口函数，用于处理 computer-use-word 节点。
    内部调用现有的 word_cua_node_inference_streaming 实现。

    Args:
        **kwargs: 传递给 Word handler 的所有参数

    Yields:
        事件流
    """
    handler = get_word_cua_handler()
    async for event in handler.word_cua_node_inference_streaming(**kwargs):
        yield event
