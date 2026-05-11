"""
Excel CUA Handler - CUA 工作流程专用的 Excel 节点处理器

实现完整的 CUA 事件流：cua_start -> cua_delta (planning) -> cua_update (actor) -> cua_end
支持 Excel 专用的 metadata 结构和两阶段执行模式 (planning -> execution)
"""

from __future__ import annotations

import asyncio
import re
import uuid
from logging import Logger
from typing import Any, AsyncGenerator, Dict, List, Optional

from useit_ai_run.utils.logger_utils import LoggerUtils
from useit_ai_run.request_manager import request_manager

from .context import SheetSnapshot, CellSnapshot
from .main import PlanningRequest, PlanningResult, plan_excel_sheet, sheet_snapshot_from_dict

logger = LoggerUtils(component_name="ExcelCUAHandler")


class ExcelCUAHandler:
    """Excel CUA 事件流处理器"""
    
    def __init__(self):
        self.planning_cache: Dict[str, PlanningResult] = {}
    
    async def excel_cua_node_inference_streaming(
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
        planner_model: str = "gpt-5.2",
        planner_api_keys: Optional[Dict] = None,
        action_type: str = "excel",
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Excel CUA 节点推理流程（异步生成器）

        支持四阶段执行：
        1. 参数规划阶段：分析用户指令，确定需要的参数
        2. 数据请求阶段：使用 cua_request 向前端请求 Excel 数据
        3. 代码生成阶段：使用 Excel 数据生成自动化脚本
        4. 代码执行阶段：发送代码到前端执行，等待结果
        """

        try:
            logger.logger.info(f"[ExcelCUAHandler] Starting Excel CUA processing for node {active_node_id}")

            # 解析节点配置
            node_data = current_node_dict.get("data", {})
            # 获取 node 配置中预设的 instruction
            node_instruction = node_data.get("instruction", "")
            # query 是用户在调用 CUA 时的实际输入，如果为空则使用 node 配置中的 instruction
            if not query:
                query = node_instruction or node_data.get("description", "")

            language = node_data.get("language", "PowerShell")
            max_context_tokens = node_data.get("max_context_tokens", 8000)

            logger.logger.info(f"[ExcelCUAHandler] Query (user prompt): {query[:100] if query else 'Empty'}...")  # 记录前100个字符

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
            sheet_name = None
            table_range = None

            # Log parameter planning input
            if logger:
                logger.log_json(
                    {
                        "active_node_id": active_node_id,
                        "query": query,  # 用户在调用 CUA 时的实际输入（最终使用的 prompt）
                        "node_data": {
                            "file_path": node_data.get("file_path"),
                            "sheet_name": node_data.get("sheet_name"),
                            "table_range": node_data.get("table_range"),
                            "language": node_data.get("language"),
                            "max_context_tokens": node_data.get("max_context_tokens"),
                            "instruction": node_instruction,  # Node 配置中预设的 instruction
                            "description": node_data.get("description")
                        }
                    },
                    "excel_param_planning_input.json",
                    log_folder
                )

            async for event in self._handle_parameter_planning_phase(
                active_node_id=active_node_id,
                user_instruction=query,
                node_data=node_data
            ):
                # 检查是否是结果事件
                if isinstance(event, tuple) and event[0] == "RESULT":
                    _, _, file_path, sheet_name, table_range = event
                else:
                    yield event

            if not file_path:
                raise ValueError("无法确定 Excel 文件路径")

            # Log parameter planning output
            if logger:
                logger.log_json(
                    {
                        "success": file_path is not None,
                        "file_path": file_path,
                        "sheet_name": sheet_name,
                        "table_range": table_range,
                        "is_active_workbook": file_path == "ACTIVE_WORKBOOK" if file_path else False
                    },
                    "excel_param_planning_output.json",
                    log_folder
                )

            # ==================== 阶段 2: 数据请求 ====================
            sheet_snapshot = None

            # Log data request input


            async for event in self._handle_data_request_phase(
                active_node_id=active_node_id,
                file_path=file_path,
                sheet_name=sheet_name,
                table_range=table_range,
                max_context_tokens=max_context_tokens,
                logger=logger,
                log_folder=log_folder
            ):
                # 检查是否是结果事件
                if isinstance(event, tuple) and event[0] == "RESULT":
                    _, sheet_snapshot = event
                else:
                    yield event

            if not sheet_snapshot:
                raise ValueError("无法获取 Excel 数据")

            # Log data request output
            if logger:
                logger.log_json(
                    {
                        "success": sheet_snapshot is not None,
                        "excel_path": sheet_snapshot.excel_path if sheet_snapshot else None,
                        "sheet_name": sheet_snapshot.sheet_name if sheet_snapshot else None,
                        "dimensions": sheet_snapshot.dimensions if sheet_snapshot else None,
                        "data_count": len(sheet_snapshot.data) if sheet_snapshot else 0,
                        "merged_cells_count": len(sheet_snapshot.merged_cells) if sheet_snapshot else 0,
                        "sample_data": [cell.__dict__ for cell in sheet_snapshot.data[:10]] if sheet_snapshot and sheet_snapshot.data else []
                    },
                    "excel_data_request_output.json",
                    log_folder
                )

            # ==================== 阶段 3: 代码生成 ====================
            cua_id = f"excel_code_gen_{active_node_id}"

            # 3.1 开始代码生成
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": 3,
                "title": "生成 Excel 自动化代码",
                "screenshotIndex": 0
            }

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"基于用户指令'{query}'和 Excel 数据生成 {language} 脚本",
                "kind": "planner"
            }

            # 3.2 创建 planning 请求
            planning_request = PlanningRequest(
                sheet_snapshot=sheet_snapshot,
                user_instruction=query,
                language=language,
                llm_model=planner_model,
                table_range=table_range,
                max_context_tokens=max_context_tokens
            )

            # Log planning request input
            if logger:
                logger.log_json(
                    {
                        "query": query,  # 用户实际输入的 prompt
                        "language": language,
                        "llm_model": planner_model,
                        "table_range": table_range,
                        "max_context_tokens": max_context_tokens,
                        "sheet_dimensions": sheet_snapshot.dimensions,
                        "excel_path": sheet_snapshot.excel_path,
                        "sheet_name": sheet_snapshot.sheet_name
                    },
                    "excel_code_gen_input.json",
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
                lambda: plan_excel_sheet(planning_request, api_keys=planner_api_keys)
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
                    "excel_code_gen_output.json",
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
                            "Observation": f"Excel 脚本生成失败: {planning_result.error}",
                            "Reasoning": "LLM 规划阶段出现错误",
                            "Action": "报告错误，需要检查输入参数",
                            "node_completion_summary": f"节点规划失败: {planning_result.error}",
                            "excel_planning": planning_result.__dict__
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
                        "tool_name": "excel",
                        "config": {
                            "language": language.lower(),
                            "execution_mode": "local",
                            "sheet_name": sheet_snapshot.sheet_name,
                            "table_range": table_range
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
            exec_cua_id = f"excel_execution_{active_node_id}"

            yield {
                "type": "cua_start",
                "cuaId": exec_cua_id,
                "step": 4,
                "title": "发送代码到前端执行",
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
                        "type": "excel_execute_code",
                        "payload": {
                            "generated_code": planning_result.generated_code,
                            "language": planning_result.language,
                            "excel_path": sheet_snapshot.excel_path,
                            "sheet_name": sheet_snapshot.sheet_name,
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
                        "Reasoning": f"分析了 Excel 数据（{sheet_snapshot.dimensions.get('rows', 0)} 行 x {sheet_snapshot.dimensions.get('cols', 0)} 列），生成了自动化脚本",
                        "Action": "等待前端执行器完成代码执行",
                        "node_completion_summary": "等待执行结果",
                        "token_usage": planning_result.token_usage,
                        "excel_planning": {
                            "operation_intent": planning_result.operation_intent,
                            "generated_code": planning_result.generated_code,
                            "language": planning_result.language,
                            "warnings": planning_result.warnings,
                            "sheet_dimensions": sheet_snapshot.dimensions,
                            "file_path": file_path
                        }
                    }
                }
            }

        except Exception as e:
            logger.logger.error(f"[ExcelCUAHandler] Error in excel_cua_node_inference_streaming: {str(e)}", exc_info=True)

            # 错误时也要发送 cua_end 保证流程完整性
            yield {
                "type": "cua_end",
                "cuaId": f"excel_{active_node_id}",
                "status": "error",
                "title": "Excel 处理失败",
                "action": {"type": "error", "message": str(e)}
            }

            yield {
                "type": "node_complete",
                "content": {
                    "vlm_plan": {
                        "is_node_completed": False,
                        "Observation": f"Excel 处理失败: {str(e)}",
                        "Reasoning": "发生异常错误，无法继续处理",
                        "Action": "报告错误，等待人工干预",
                        "node_completion_summary": f"节点执行失败: {str(e)}",
                        "excel_planning": None
                    }
                }
            }
    
    async def _handle_parameter_planning_phase(
        self,
        active_node_id: str,
        user_instruction: str,
        node_data: Dict[str, Any]
    ) -> AsyncGenerator[tuple[str, str, str, Optional[str]], None]:
        """
        阶段 1: 参数规划（使用 AI）

        目标：根据 node 配置和 query，调用 AI 分析并规划 cua_request 的参数
        这些参数将传递给 Local Engine 的 ExcelController._get_snapshot()

        参数对齐 _get_snapshot 需求：
        - file_path (必需): Excel 文件路径或 "ACTIVE_WORKBOOK"
        - sheet_name (必需): 工作表名称
        - table_range (可选): 表格范围

        Returns:
            ("RESULT", cua_id, file_path, sheet_name, table_range)
        """
        cua_id = f"excel_param_plan_{active_node_id}"

        yield {
            "type": "cua_start",
            "cuaId": cua_id,
            "step": 1,
            "title": "AI 规划 Excel 数据请求参数",
            "screenshotIndex": 0
        }

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"分析用户指令和 node 配置...",
            "kind": "planner"
        }

        # 调用 AI 规划参数
        from .core.llm.run_llm import run_llm

        # 构建 prompt
        prompt = self._build_parameter_planning_prompt(user_instruction, node_data)

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "调用 AI 解析参数需求...",
            "kind": "planner"
        }

        try:
            # 调用 LLM
            messages = [{"content": prompt}]
            system_prompt = (
                "你是一个 Excel 参数规划专家。根据用户指令和配置，确定需要请求的 Excel 数据参数。"
                "必须返回 JSON 格式的参数配置。"
            )

            response_text, token_usage = run_llm(
                messages=messages,
                system=system_prompt,
                llm="gpt-4o-mini",  # 使用快速模型
                max_tokens=500,
                temperature=0,
                api_keys=None  # 使用默认配置
            )

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"AI 分析完成，Token 使用: {token_usage}",
                "kind": "planner"
            }

            # 解析 AI 返回的参数
            import json
            import re

            # 提取 JSON
            json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
            if json_match:
                params = json.loads(json_match.group(0))
            else:
                raise ValueError(f"无法从 AI 响应中提取 JSON: {response_text}")

            # 提取参数（带默认值）
            file_path = params.get("file_path") or "ACTIVE_WORKBOOK"
            sheet_name = params.get("sheet_name") or "Sheet1"
            table_range = params.get("table_range")

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"✓ AI 规划结果: file_path={file_path}, sheet_name={sheet_name}, table_range={table_range or 'None'}",
                "kind": "planner"
            }

        except Exception as e:
            # AI 规划失败，使用备用方案
            logger.logger.warning(f"[ExcelCUAHandler] AI 参数规划失败: {e}，使用备用规则")

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"AI 规划失败，使用备用规则提取参数",
                "kind": "planner"
            }

            # 备用方案：简单规则提取
            file_path = node_data.get("file_path")
            if not file_path:
                file_path = self._extract_file_path_from_instruction(user_instruction)
                if not file_path:
                    file_path = "ACTIVE_WORKBOOK"

            sheet_name = node_data.get("sheet_name")
            if not sheet_name:
                sheet_name = self._extract_sheet_name_from_instruction(user_instruction)
                if not sheet_name:
                    sheet_name = "Sheet1"

            table_range = node_data.get("table_range")

        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed",
            "title": "参数规划完成"
        }

        # 返回规划好的参数
        yield ("RESULT", cua_id, file_path, sheet_name, table_range)

    async def _handle_data_request_phase(
        self,
        active_node_id: str,
        file_path: str,
        sheet_name: str,
        table_range: Optional[str],
        max_context_tokens: int,
        logger: Optional[Logger] = None,
        log_folder: Optional[str] = None
    ) -> AsyncGenerator[SheetSnapshot, None]:
        """
        阶段 2: 数据请求

        使用 cua_request 向前端请求 Excel 数据

        Returns:
            SheetSnapshot 对象
        """
        cua_id = f"excel_data_req_{active_node_id}"
        request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

        # 1. 开始数据请求阶段
        yield {
            "type": "cua_start",
            "cuaId": cua_id,
            "step": 2,
            "title": "请求 Excel 数据",
            "screenshotIndex": 0
        }

        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"准备请求 Excel 快照数据：{file_path}, 工作表 {sheet_name}",
            "kind": "planner"
        }

        # 2. 创建 Future（在 request_manager 中注册）
        request_manager.create_request(request_id)

        # 3. 发出 cua_request 事件
        cua_request =  {
            "type": "cua_request",
            "cuaId": cua_id,
            "requestId": request_id,
            "requestType": "excel_snapshot",
            "params": {
                "file_path": file_path,
                "sheet_name": sheet_name,
                "snapshot_type": "full",
                "specific_sheet": sheet_name,
                "include_formulas": True,
                "include_charts": False,
                "include_pivot_tables": False,
                "table_range": table_range,
                "max_rows": self._calculate_max_rows(max_context_tokens)
            },
            "timeout": 60,
            "description": f"获取 Excel 文件 {file_path} 的工作表 {sheet_name} 数据"
        }
        
        yield cua_request
        if logger:
            logger.log_json(
                cua_request,
                "excel_data_request_input.json",
                log_folder
            )
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "已发送数据请求，等待前端返回 Excel 快照...",
            "kind": "planner"
        }

        # 4. 等待数据返回（阻塞）
        try:
            excel_data = await request_manager.wait_for_response(request_id, timeout=60)

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"收到 Excel 数据，工作簿: {excel_data.get('workbook_name', 'Unknown')}",
                "kind": "planner"
            }

            # 5. 转换为 SheetSnapshot 对象
            sheet_snapshot = self._convert_excel_data_to_snapshot(
                excel_data,
                file_path,
                sheet_name
            )

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"数据转换完成，行数: {sheet_snapshot.dimensions.get('rows', 0)}, 列数: {sheet_snapshot.dimensions.get('cols', 0)}",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "completed",
                "title": "Excel 数据获取成功"
            }

            # 返回结果
            yield ("RESULT", sheet_snapshot)

        except asyncio.TimeoutError:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": "Excel 数据请求超时，使用默认配置",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "title": "Excel 数据获取超时"
            }

            # 返回默认 snapshot
            yield ("RESULT", self._create_default_snapshot(file_path, sheet_name))

        except Exception as e:
            logger.logger.error(f"[ExcelCUAHandler] Excel 数据请求失败: {e}", exc_info=True)

            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"Excel 数据请求失败: {str(e)}，使用默认配置",
                "kind": "planner"
            }

            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "title": f"Excel 数据获取失败: {str(e)}"
            }

            # 返回默认 snapshot
            yield ("RESULT", self._create_default_snapshot(file_path, sheet_name))

    async def _handle_planning_phase(
        self,
        active_node_id: str,
        user_instruction: str,
        language: str,
        sheet_name: str,
        table_range: Optional[str],
        max_context_tokens: int,
        planner_model: str,
        planner_api_keys: Optional[Dict],
        uia_data: Optional[Dict],
        current_node_dict: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """处理 Planning 阶段的 CUA 事件流"""
        
        cua_id = f"excel_{active_node_id}"
        
        # 1. CUA 步骤开始
        yield {
            "type": "cua_start", 
            "cuaId": cua_id, 
            "step": 1, 
            "title": "Excel 数据处理", 
            "screenshotIndex": 0
        }
        
        # 2. 解析 Excel 快照数据
        excel_snapshot = None
        if uia_data and "excel_snapshot" in uia_data:
            try:
                excel_snapshot = sheet_snapshot_from_dict(uia_data["excel_snapshot"])
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": f"获取到 Excel 快照数据，工作表: {excel_snapshot.sheet_name}，维度: {excel_snapshot.dimensions}",
                    "kind": "planner"
                }
            except Exception as e:
                yield {
                    "type": "cua_delta",
                    "cuaId": cua_id,
                    "reasoning": f"解析 Excel 快照数据失败: {str(e)}，将使用默认配置",
                    "kind": "planner"
                }
        
        if excel_snapshot is None:
            # 创建默认快照用于测试
            from .context import CellSnapshot
            excel_snapshot = SheetSnapshot(
                excel_path="/default/path.xlsx",
                sheet_name=sheet_name,
                dimensions={"rows": 100, "cols": 10},
                data=[],
                merged_cells=[]
            )
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": "未提供 Excel 快照数据，使用默认配置进行规划",
                "kind": "planner"
            }
        
        # 3. Planning 思考过程（流式输出）
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"分析用户指令: {user_instruction}",
            "kind": "planner"
        }
        
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": f"目标工作表: {excel_snapshot.sheet_name}，使用 {language} 语言生成脚本",
            "kind": "planner"
        }
        
        # 4. 异步执行 planning
        planning_request = PlanningRequest(
            sheet_snapshot=excel_snapshot,
            user_instruction=user_instruction,
            language=language,
            llm_model=planner_model,
            table_range=table_range,
            max_context_tokens=max_context_tokens
        )
        
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "开始生成 Excel 自动化脚本...",
            "kind": "planner"
        }
        
        # 在线程池中执行同步的 planning 函数
        loop = asyncio.get_event_loop()
        planning_result = await loop.run_in_executor(
            None, lambda: plan_excel_sheet(planning_request, api_keys=planner_api_keys)
        )
        
        # 5. 处理 planning 结果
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
                "title": "Excel 脚本生成失败",
                "action": {"type": "error", "message": planning_result.error}
            }
            
            yield {
                "type": "node_complete",
                "content": {
                    "vlm_plan": {
                        "is_node_completed": False,
                        "Observation": f"Excel 脚本生成失败: {planning_result.error}",
                        "Reasoning": "LLM 规划阶段出现错误",
                        "Action": "报告错误，需要检查输入参数",
                        "node_completion_summary": f"节点规划失败: {planning_result.error}",
                        "excel_planning": planning_result.__dict__
                    }
                }
            }
            return
        
        # 缓存 planning 结果
        self.planning_cache[active_node_id] = planning_result
        
        yield {
            "type": "cua_delta",
            "cuaId": cua_id,
            "reasoning": "脚本生成成功，准备发送到前端执行",
            "kind": "planner"
        }
        
        # 6. Actor 执行代码生成
        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": {
                "type": "code",
                "metadata": {
                    "tool_name": "excel",
                    "config": {
                        "language": planning_result.language.lower(),
                        "execution_mode": "local",
                        "sheet_name": excel_snapshot.sheet_name,
                        "table_range": table_range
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
        
        # 7. 发送 tool_call 请求前端执行（兼容现有系统）
        yield {
            "type": "tool_call",
            "content": {
                "action": {
                    "type": "excel_execute_code",
                    "payload": {
                        "generated_code": planning_result.generated_code,
                        "language": planning_result.language,
                        "excel_path": excel_snapshot.excel_path,
                        "sheet_name": excel_snapshot.sheet_name,
                        "operation_intent": planning_result.operation_intent
                    }
                }
            }
        }
        
        # 8. CUA 步骤完成（Planning 阶段）
        yield {
            "type": "cua_end",
            "cuaId": cua_id,
            "status": "completed",
            "title": "Excel 脚本生成完成",
            "action": {
                "type": "excel_planning", 
                "code_lines": len((planning_result.generated_code or "").split('\n')),
                "warnings": len(planning_result.warnings)
            }
        }
        
        # 9. 节点暂时完成（等待执行结果）
        yield {
            "type": "node_complete",
            "content": {
                "vlm_plan": {
                    "is_node_completed": False,  # 等待执行结果
                    "Observation": f"已生成 {planning_result.language} 脚本，等待前端执行",
                    "Reasoning": f"根据用户指令'{user_instruction}'分析Excel结构并生成了自动化脚本",
                    "Action": "已发送脚本到前端执行器，等待执行反馈",
                    "node_completion_summary": "Planning 阶段完成，等待 Execution 阶段",
                    "token_usage": planning_result.token_usage,
                    "excel_planning": {
                        "operation_intent": planning_result.operation_intent,
                        "generated_code": planning_result.generated_code,
                        "language": planning_result.language,
                        "warnings": planning_result.warnings
                    }
                }
            }
        }
    
    async def _handle_execution_result(
        self,
        active_node_id: str,
        execution_result: Dict[str, Any],
        current_node_dict: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """处理执行结果的 CUA 事件流（第二阶段）"""
        
        cua_id = f"excel_execution_{active_node_id}"
        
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
            "title": "Excel 脚本执行结果",
            "screenshotIndex": 0
        }
        
        # 2. 分析执行结果
        if execution_success:
            yield {
                "type": "cua_delta",
                "cuaId": cua_id,
                "reasoning": f"Excel 脚本执行成功，耗时 {execution_time} 秒",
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
                "reasoning": f"Excel 脚本执行失败: {execution_error}",
                "kind": "planner"
            }
        
        # 3. 更新执行结果
        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": {
                "type": "code",
                "metadata": {
                    "tool_name": "excel",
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
            "title": "Excel 执行完成" if execution_success else "Excel 执行失败",
            "action": {
                "type": "excel_execution",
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
                    "Observation": f"Excel 操作{'成功' if execution_success else '失败'}完成",
                    "Reasoning": "前端执行器已完成脚本执行并返回结果",
                    "Action": f"Excel 自动化任务{'成功' if execution_success else '失败'}",
                    "node_completion_summary": f"节点执行完成，生成了 {len(generated_files)} 个文件" if execution_success else f"节点执行失败: {execution_error}",
                    "token_usage": planning_result.token_usage if planning_result else {},
                    "excel_planning": {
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

    def _convert_excel_data_to_snapshot(
        self,
        excel_data: Dict[str, Any],
        file_path: str,
        sheet_name: str
    ) -> SheetSnapshot:
        """
        将 Local Engine 返回的 Excel 数据转换为 SheetSnapshot 对象

        Args:
            excel_data: Local Engine 返回的数据（新格式）
                {
                    "success": true,
                    "data": {
                        "sheet_name": "Sheet2",
                        "dimensions": {"rows": 235, "cols": 28},
                        "data": [{"row": 1, "col": "A", "value": ...}],
                        "merged_cells": [...]
                    }
                }
            file_path: Excel 文件路径
            sheet_name: 目标工作表名称

        Returns:
            SheetSnapshot 对象
        """
        # 🔍 调试日志
        print("=" * 80)
        print("[_convert_excel_data_to_snapshot] 开始转换数据")
        print(f"  excel_data keys: {list(excel_data.keys())}")
        print(f"  excel_data.success: {excel_data.get('success')}")
        print("=" * 80)

        # 检查是否为新格式（包含 success 和 data 字段）
        if "success" in excel_data and "data" in excel_data:
            # 新格式：从 Local Engine (ExcelController) 返回
            if not excel_data.get("success"):
                print(f"[_convert_excel_data_to_snapshot] ❌ success=False, error: {excel_data.get('error')}")
                return self._create_default_snapshot(file_path, sheet_name)

            sheet_data = excel_data.get("data", {})
            print(f"[_convert_excel_data_to_snapshot] ✅ 使用新格式，sheet_data keys: {list(sheet_data.keys())}")

            # 从新格式提取数据
            actual_sheet_name = sheet_data.get("sheet_name", sheet_name)
            dimensions = sheet_data.get("dimensions", {"rows": 0, "cols": 0})
            cell_data = sheet_data.get("data", [])
            merged_cells_data = sheet_data.get("merged_cells", [])

            # 转换为 CellSnapshot 列表
            cell_snapshots = []
            for cell_dict in cell_data:
                # 新格式的 cell 已经匹配 CellSnapshot 结构
                # {"row": 1, "col": "A", "col_idx": 1, "value": ..., "formula": ..., "data_type": "n", "is_merged": False}
                cell_snapshot = CellSnapshot(
                    row=cell_dict.get("row"),
                    col=cell_dict.get("col"),  # 字母形式，如 "A"
                    col_idx=cell_dict.get("col_idx"),
                    value=cell_dict.get("value"),
                    formula=cell_dict.get("formula"),
                    data_type=cell_dict.get("data_type", "n"),
                    is_merged=cell_dict.get("is_merged", False)
                )
                cell_snapshots.append(cell_snapshot)

            # 转换合并单元格信息
            # SheetSnapshot 期望 List[str]，格式如 "A1:B2"
            merged_cells = []
            for merged_item in merged_cells_data:
                # 兼容两种格式：
                # 1) Local Engine dict 格式: {"start_row": 1, "start_col": 2, "end_row": 1, "end_col": 3}
                # 2) 已经是范围字符串: "B1:C1"
                if isinstance(merged_item, str):
                    if merged_item.strip():
                        merged_cells.append(merged_item.strip())
                    continue

                if isinstance(merged_item, dict):
                    start_col_letter = self._col_to_letter(int(merged_item.get("start_col", 1) or 1))
                    end_col_letter = self._col_to_letter(int(merged_item.get("end_col", 1) or 1))
                    start_row = int(merged_item.get("start_row", 1) or 1)
                    end_row = int(merged_item.get("end_row", 1) or 1)

                    range_str = f"{start_col_letter}{start_row}:{end_col_letter}{end_row}"
                    merged_cells.append(range_str)
                    continue

                # 其他未知格式：忽略，避免崩溃
                continue

            print(f"[_convert_excel_data_to_snapshot] ✅ 转换完成")
            print(f"  dimensions: {dimensions}")
            print(f"  cell_snapshots: {len(cell_snapshots)} 个")
            print(f"  merged_cells: {len(merged_cells)} 个")

            # 创建 SheetSnapshot
            sheet_snapshot = SheetSnapshot(
                excel_path=file_path,
                sheet_name=actual_sheet_name,
                dimensions=dimensions,
                data=cell_snapshots,
                merged_cells=merged_cells
            )

            return sheet_snapshot

        else:
            # 旧格式兼容（保留原有逻辑）
            print(f"[_convert_excel_data_to_snapshot] 使用旧格式")

            # 找到目标工作表
            target_sheet = None
            for sheet in excel_data.get("sheets", []):
                if sheet.get("name") == sheet_name:
                    target_sheet = sheet
                    break

            if not target_sheet:
                # 如果没找到，使用第一个工作表
                sheets = excel_data.get("sheets", [])
                if sheets:
                    target_sheet = sheets[0]
                    sheet_name = target_sheet.get("name", "Sheet1")
                    logger.logger.warning(
                        f"[ExcelCUAHandler] 未找到工作表 {sheet_name}，使用第一个工作表"
                    )
                else:
                    # 没有工作表，返回空 snapshot
                    return self._create_default_snapshot(file_path, sheet_name)

            # 提取数据
            values = target_sheet.get("values", [])
            formulas = target_sheet.get("formulas", [])
            used_range = target_sheet.get("used_range", {"rows": 0, "columns": 0})

            # 转换为 CellSnapshot 列表
            cell_snapshots = []
            for row_idx, row_values in enumerate(values):
                for col_idx, cell_value in enumerate(row_values):
                    formula = None
                    if formulas and row_idx < len(formulas) and col_idx < len(formulas[row_idx]):
                        formula = formulas[row_idx][col_idx]

                    cell_snapshot = CellSnapshot(
                        row=row_idx + 1,
                        col=col_idx + 1,
                        value=cell_value,
                        formula=formula,
                        address=f"{self._col_to_letter(col_idx + 1)}{row_idx + 1}"
                    )
                    cell_snapshots.append(cell_snapshot)

            # 创建 SheetSnapshot
            sheet_snapshot = SheetSnapshot(
                excel_path=file_path,
                sheet_name=sheet_name,
                dimensions={
                    "rows": used_range.get("rows", 0),
                    "cols": used_range.get("columns", 0)
                },
                data=cell_snapshots,
                merged_cells=[]  # TODO: 如果 Local Engine 提供合并单元格信息，在这里解析
            )

            return sheet_snapshot

    def _col_to_letter(self, col_num: int) -> str:
        """将列号转换为字母（1 -> A, 27 -> AA）"""
        result = ""
        while col_num > 0:
            col_num -= 1
            result = chr(col_num % 26 + ord('A')) + result
            col_num //= 26
        return result

    def _calculate_max_rows(self, max_context_tokens: int) -> int:
        """根据 token 限制计算最大行数"""
        # 假设每行平均 10 个 token
        # 保留一些 token 给其他上下文
        return min(max_context_tokens // 10, 1000)

    def _create_default_snapshot(
        self,
        file_path: str,
        sheet_name: str
    ) -> SheetSnapshot:
        """创建默认的空 SheetSnapshot"""
        return SheetSnapshot(
            excel_path=file_path,
            sheet_name=sheet_name,
            dimensions={"rows": 0, "cols": 0},
            data=[],
            merged_cells=[]
        )

    def _extract_file_path_from_instruction(self, instruction: str) -> Optional[str]:
        """从用户指令中提取文件路径"""
        # 匹配常见的文件路径模式
        path_patterns = [
            r'[A-Z]:\\[^\\/:*?"<>|\r\n]+\.xlsx?',  # Windows 路径
            r'/[^/:*?"<>|\r\n]+\.xlsx?',           # Unix 路径
        ]

        for pattern in path_patterns:
            match = re.search(pattern, instruction)
            if match:
                return match.group(0)

        return None

    def _extract_sheet_name_from_instruction(self, instruction: str) -> Optional[str]:
        """从用户指令中提取工作表名称"""
        # 匹配 "工作表 XXX" 或 "sheet XXX"
        patterns = [
            r'工作表["\']?([^"\']+)["\']?',
            r'sheet["\s]+([^"\']+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, instruction, re.IGNORECASE)
            if match:
                return match.group(1).strip()

        return None

    def _build_parameter_planning_prompt(self, query: str, node_data: Dict[str, Any]) -> str:
        """
        构建参数规划的 AI prompt

        Args:
            query: 用户输入的 prompt
            node_data: Node 配置数据

        Returns:
            完整的 prompt 字符串
        """
        prompt = f"""# Excel 数据请求参数规划任务

你是一个 Excel 参数规划专家。根据用户的指令和 node 配置，确定需要请求哪些 Excel 数据。

## 用户指令
{query or "（用户未提供指令）"}

## Node 配置
- file_path: {node_data.get("file_path") or "未配置"}
- sheet_name: {node_data.get("sheet_name") or "未配置"}
- table_range: {node_data.get("table_range") or "未配置"}

## 任务要求

分析上述信息，确定以下参数：

1. **file_path** (必需)
   - 如果 node 配置中有 file_path，优先使用
   - 否则尝试从用户指令中提取 Excel 文件路径
   - 如果都没有，使用 "ACTIVE_WORKBOOK"（表示当前活动的 Excel 文件）

2. **sheet_name** (必需)
   - 如果 node 配置中有 sheet_name，优先使用
   - 否则尝试从用户指令中提取工作表名称（如 "Sheet1", "销售数据" 等）
   - 如果都没有，使用 "Sheet1"

3. **table_range** (可选)
   - 如果 node 配置中有 table_range，使用该值
   - 否则从用户指令中提取范围（如 "A1:F100", "1:360" 等）
   - 如果都没有，返回 null

## 返回格式

**必须**返回纯 JSON 格式，不要包含任何解释文字：

```json
{{
  "file_path": "C:\\\\data.xlsx" 或 "ACTIVE_WORKBOOK",
  "sheet_name": "Sheet1",
  "table_range": "A1:F100" 或 null
}}
```

## 示例

### 示例 1
用户指令: "将第一列的数值翻倍"
Node 配置: file_path=未配置, sheet_name=未配置

返回:
```json
{{
  "file_path": "ACTIVE_WORKBOOK",
  "sheet_name": "Sheet1",
  "table_range": null
}}
```

### 示例 2
用户指令: "打开 C:\\\\report.xlsx 的销售数据工作表，统计总和"
Node 配置: file_path=未配置, sheet_name=未配置

返回:
```json
{{
  "file_path": "C:\\\\report.xlsx",
  "sheet_name": "销售数据",
  "table_range": null
}}
```

### 示例 3
用户指令: "处理 A1 到 F100 的数据"
Node 配置: file_path="C:\\\\data.xlsx", sheet_name="Sheet2"

返回:
```json
{{
  "file_path": "C:\\\\data.xlsx",
  "sheet_name": "Sheet2",
  "table_range": "A1:F100"
}}
```

现在请分析并返回 JSON 参数配置。记住：**只返回 JSON，不要有其他文字**。
"""
        return prompt


# 全局实例
_excel_cua_handler: Optional[ExcelCUAHandler] = None


def get_excel_cua_handler() -> ExcelCUAHandler:
    """获取全局 Excel CUA handler 实例（单例）"""
    global _excel_cua_handler
    if _excel_cua_handler is None:
        _excel_cua_handler = ExcelCUAHandler()
    return _excel_cua_handler


# 便捷函数入口
async def excel_cua_node_inference_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """Excel CUA 节点推理入口函数"""
    handler = get_excel_cua_handler()
    async for event in handler.excel_cua_node_inference_streaming(**kwargs):
        yield event


# ==================== 新架构兼容接口 ====================

async def handle_node_streaming(**kwargs) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Excel 节点处理主函数（新架构统一接口）

    这是符合新架构规范的入口函数，用于处理 computer-use-excel 节点。
    内部调用现有的 excel_cua_node_inference_streaming 实现。

    Args:
        **kwargs: 传递给 Excel handler 的所有参数

    Yields:
        事件流
    """
    handler = get_excel_cua_handler()
    async for event in handler.excel_cua_node_inference_streaming(**kwargs):
        yield event