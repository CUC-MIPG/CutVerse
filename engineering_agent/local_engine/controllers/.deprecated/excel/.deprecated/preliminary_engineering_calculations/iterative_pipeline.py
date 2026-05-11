"""
Iterative Excel Automation Pipeline
Multi-round dialogue-based Excel modification with convergence checking
"""
import os
import sys
import json
import time
from pathlib import Path
from typing import Union, Any

# Ensure we can import local modules
sys.path.insert(0, str(Path(__file__).parent))

# Import Windows GUI library for window management
try:
    import win32gui
    WIN32GUI_AVAILABLE = True
except ImportError:
    WIN32GUI_AVAILABLE = False
    print("Warning: win32gui not available, window management may be limited")

from excel_screenshot import ExcelScreenshotCapture
from excel_validator import ExcelDataValidator
from stage1_analyzer import PromptGenerator
from json_executor import JsonBasedExecutor
from excel_header_mapper import ExcelHeaderMapper


class IterativeExcelPipeline:
    """
    Multi-round iterative Excel automation pipeline (JSON-based approach)
    """

    def __init__(self, workspace_dir: Path = None, conversation_dir: Path = None):
        if workspace_dir is None:
            workspace_dir = Path(__file__).parent / "test_space"

        if conversation_dir is None:
            conversation_dir = Path(__file__).parent / "conv_his"

        self.workspace_dir = workspace_dir
        self.workspace_dir.mkdir(parents=True, exist_ok=True)

        self.conversation_dir = conversation_dir
        self.conversation_dir.mkdir(parents=True, exist_ok=True)

        # Initialize components
        self.screenshot_capture = ExcelScreenshotCapture()
        self.validator = ExcelDataValidator(lower_bound=-0.5, upper_bound=2.0)
        self.stage1_analyzer = PromptGenerator(conversation_dir)
        self.json_executor = None
        self.iteration_history = []
        self.column_map = None  # Will be populated after header detection

    def run_iterative_pipeline(
        self,
        excel_file_path: Union[str, Path],
        max_iterations: int = 25,
        llm_model: str = "gpt-5.1",
        api_keys: dict = None,
        callback=None
    ) -> dict:
        """
        Run text-based iterative pipeline with smart navigation.
        """
        
        def _notify(message_type: str, content: Any):
            if callback:
                callback({"type": message_type, "content": content})

        def _notify_step(step_name: str, status: str, message: str, round_num: int = None):
            """发送详细的计算步骤事件"""
            if callback:
                event = {
                    "type": "calc_step",
                    "step": step_name,
                    "status": status,
                    "message": message
                }
                if round_num is not None:
                    event["round"] = round_num
                callback(event)

        _notify_step("initialization", "running", "🔄 正在初始化计算流程...")
        print("\n" + "=" * 80)
        print("ITERATIVE EXCEL AUTOMATION PIPELINE (PURE TEXT)")
        print("=" * 80)

        start_time = time.time()
        
        # 引入必要的组件
        try:
            from excel_text_context import ExcelTextContextGenerator
        except ImportError:
            return {"success": False, "error": "Missing excel_text_context module"}
        
        # Step 1: Open Excel file
        try:
            excel_file_path = Path(excel_file_path)
            if not excel_file_path.exists():
                return {"success": False, "error": f"File not found: {excel_file_path}"}

            print(f"\n[Initialization] Opening Excel file...")
            excel_app, workbook = self.screenshot_capture.open_excel_file(
                str(excel_file_path),
                visible=True,
                position_left_3_4=True
            )

            # 检测表头并生成自定义模板
            print(f"\n[Header Detection] Analyzing Excel headers...")
            header_mapper = ExcelHeaderMapper(excel_file_path)
            self.column_map = header_mapper.detect_headers()

            print(f"\n=== Detected Column Mapping ===")
            for col_name, col_letter in self.column_map.items():
                print(f"  {col_name}: 列{col_letter}")

            # 保存列映射
            column_map_path = self.conversation_dir / "column_mapping.json"
            header_mapper.save_column_mapping(column_map_path)

            # 生成自定义的 prompt 模板
            template_dir = Path(__file__).parent
            custom_prompt_path = self.conversation_dir / "prompt_template_current.md"
            header_mapper.generate_prompt_from_template(
                template_dir / "prompt_template_neat2.md",
                custom_prompt_path
            )

            # 生成自定义的 PowerShell 模板
            ps_template_current_dir = self.conversation_dir / "ps_template_current"
            header_mapper.generate_ps_template(
                template_dir / "ps_template",
                ps_template_current_dir
            )

            # 初始化组件 - 使用自定义的 PS 模板目录
            # 配置文件路径：主目录下的config.json
            config_path = template_dir / "config.json"
            self.json_executor = JsonBasedExecutor(
                ps_template_dir=ps_template_current_dir,
                workspace_dir=self.conversation_dir,
                excel_path=str(excel_file_path.absolute()),
                config_path=config_path
            )

            # 初始化文本上下文生成器
            context_generator = ExcelTextContextGenerator(excel_file_path)

            print(f"✓ Components initialized successfully")
            _notify_step("initialization", "completed", "✅ 初始化完成")

        except Exception as e:
            return {"success": False, "error": f"Initialization failed: {str(e)}"}

        # Step 2: Iterative Loop
        current_round = 0
        is_finished = False
        
        while current_round < max_iterations and not is_finished:
            current_round += 1
            _notify("round_start", {"round": current_round, "total": max_iterations})
            _notify_step("round_start", "running", f"📍 第 {current_round} 轮迭代", round_num=current_round)

            print(f"\n{'#' * 80}")
            print(f"# ITERATION {current_round}/{max_iterations}")
            print(f"{'#' * 80}")
            
            iteration_start = time.time()
            try:
                sheet = workbook.ActiveSheet
                window = excel_app.ActiveWindow
            except Exception as e:
                print(f"Error accessing Excel window: {e}")
                break

            try:
                # =============================================================
                # 1. 导航与定位
                # =============================================================
                _notify_step("navigation", "running", "🔄 正在定位数据范围...", round_num=current_round)
                # 规则 1: 第一个iteration，无论在哪，永远回滚到最顶行
                if current_round == 1:
                    print("\n[Navigation] Round 1: Forcing scroll to TOP (Row 1)")

                    # 先将 Excel 窗口置于顶层，让用户能看到
                    if WIN32GUI_AVAILABLE:
                        try:
                            hwnd = excel_app.Hwnd
                            win32gui.SetForegroundWindow(hwnd)
                            print("  -> Excel window brought to foreground")
                        except Exception as e:
                            print(f"  -> Warning: Could not bring Excel to foreground: {e}")
                    else:
                        print("  -> Warning: win32gui not available, skipping window activation")

                    import time as t_sys
                    t_sys.sleep(0.3)  # 短暂等待窗口切换完成

                    # 然后滚动到第一行
                    window.ScrollRow = 1
                    t_sys.sleep(0.5)

                # 获取当前可见范围
                try:
                    visible_range = window.VisibleRange
                    top_row = int(visible_range.Row)
                    visible_count = int(visible_range.Rows.Count)
                    bottom_row = top_row + visible_count - 1
                except Exception as e:
                    print(f"Error reading VisibleRange: {e}")
                    top_row, bottom_row = 1, 20

                print(f"[Status] Current Visible Range: Rows {top_row} to {bottom_row}")
                _notify_step("navigation", "completed", f"✅ 定位完成: 行 {top_row}-{bottom_row}", round_num=current_round)

                # -------------------------------------------------------------
                # [Fix] 健壮的数据结束检测 (Robust End-of-Data Check)
                # -------------------------------------------------------------
                _notify_step("validation", "running", "🔄 正在检查数据有效性...", round_num=current_round)
                # 不再只检查第一行，而是检查当前可见范围内桩号列是否有任何非空数据
                station_column = self.column_map.get("桩号", "C")
                has_data_in_view = False
                try:
                    c_view_values = sheet.Range(f"{station_column}{top_row}:{station_column}{bottom_row}").Value
                    # 处理 Range 返回值可能是 tuple 也可能是单个值的情况
                    if not isinstance(c_view_values, tuple):
                        c_view_values = ((c_view_values,),)

                    for row_data in c_view_values:
                        val = row_data[0]
                        if val is not None and str(val).strip() != "":
                            has_data_in_view = True
                            break
                except Exception as e:
                    print(f"Warning: Failed to check end of data: {e}")
                    has_data_in_view = True # 出错时保守起见，假设有数据

                if not has_data_in_view:
                    print(f"✓ Detected end of data (Column {station_column} is empty in Rows {top_row}-{bottom_row}). Process Complete.")
                    _notify_step("validation", "completed", "✅ 数据处理完成，未发现更多数据", round_num=current_round)
                    is_finished = True
                    break
                # -------------------------------------------------------------

                # =============================================================
                # 2. 检查可见范围内的有效性
                # =============================================================
                # 使用 find_first_invalid_row_in_range 方法
                diff_column = self.column_map.get("差值", "J")
                first_invalid = self.validator.find_first_invalid_row_in_range(
                    workbook,
                    start_row=top_row,
                    end_row=bottom_row,
                    column=diff_column
                )

                # =============================================================
                # 3. 分支逻辑
                # =============================================================
                if first_invalid is None:
                    # 分支 A: 当前可见区域符合要求 -> 翻页
                    print(f"\n✓ Visible range ({top_row}-{bottom_row}) is VALID.")
                    print(f"  -> Action: PageDown and continue to next iteration.")
                    _notify_step("validation", "completed", f"✅ 范围 {top_row}-{bottom_row} 有效，向下滚动", round_num=current_round)

                    window.LargeScroll(Down=1)
                    # 暂停一下，确保Excel界面滚动完成
                    t_sys.sleep(0.5)

                    self._record_iteration(current_round, {"action": "page_down"}, {"status": "skipped"}, None, iteration_start)
                    continue

                else:
                    # 分支 B: 发现超标 J 值 -> 修复
                    print(f"\n✗ Found invalid row in view.")
                    print(f"  First invalid row: {first_invalid}")
                    _notify_step("validation", "completed", f"⚠️ 发现异常行: {first_invalid}", round_num=current_round)

                    # 计算回滚位置 (Context Focus)，确保上下文
                    target_scroll = max(1, first_invalid - 6)
                    print(f"  -> Action: Scroll to row {target_scroll} (Context Focus)")

                    window.ScrollRow = target_scroll
                    t_sys.sleep(0.5)
                    
                    # 更新视图参数（因为滚动了，视图范围变了，需要重新抓取给LLM）
                    new_visible_range = window.VisibleRange
                    new_top = int(new_visible_range.Row)
                    new_bottom = new_top + int(new_visible_range.Rows.Count) - 1
                    print(f"  [Status] Re-focused View: Rows {new_top} to {new_bottom}")

                    # 4. 生成文本上下文
                    _notify_step("context_generation", "running", f"🔄 正在生成上下文 (行 {new_top}-{new_bottom})...", round_num=current_round)

                    # 使用动态列映射
                    relevant_columns = [
                        self.column_map.get("控制", "A"),
                        self.column_map.get("桩号", "C"),
                        "E",  # 目标值列（如果需要也可以加入列映射）
                        self.column_map.get("地面", "G"),
                        self.column_map.get("差值", "J"),
                        self.column_map.get("比降", "K")
                    ]

                    context_result = context_generator.generate_context(
                        sheet_name=sheet.Name,
                        columns=relevant_columns,
                        row_range=(new_top, new_bottom),
                        include_formulas=True
                    )
                    
                    if context_result.get("error"):
                        raise Exception(f"Context generation failed: {context_result['error']}")

                    context_text = context_result["context_text"]
                    _notify_step("context_generation", "completed", "✅ 上下文生成完成", round_num=current_round)

                    # 构造 Prompt 附加信息
                    prompt_additional_info = f"""
Current Visible Rows: {new_top} to {new_bottom}
Identified First Invalid Row: {first_invalid}

DATA CONTEXT (Text Representation of Visible Excel Range):
{context_text}
"""
                    
                    # 5. 调用 Stage 1 LLM
                    _notify_step("llm_analysis", "running", "🔄 正在分析 Excel 数据...", round_num=current_round)
                    stage1_result = self.stage1_analyzer.generate_prompt_with_conversation(
                        excel_app=excel_app,
                        workbook=workbook,
                        round_number=current_round,
                        llm_model=llm_model,
                        api_keys=api_keys,
                        save_screenshot=False,
                        text_context_override=prompt_additional_info,
                        first_invalid_row=first_invalid,
                        template_path_override=custom_prompt_path
                    )

                    if not stage1_result["success"]:
                        print(f"✗ Stage 1 Failed: {stage1_result.get('error')}")
                        _notify_step("llm_analysis", "error", f"❌ 分析失败: {stage1_result.get('error')}", round_num=current_round)
                        break

                    _notify_step("llm_analysis", "completed", "✅ 分析完成", round_num=current_round)

                    # 6. 执行 Stage 2
                    _notify_step("execution", "running", "🔄 正在执行修复操作...", round_num=current_round)
                    
                    if not stage1_result.get("json_response"):
                        print(f"✗ Error: No JSON response from Stage 1")
                        break

                    execution_result = self.json_executor.execute_from_json(
                        json_response=stage1_result["json_response"],
                        round_number=current_round,
                        save_script=True
                    )
                    
                    if execution_result.success:
                        print(f"✓ Execution successful.")
                        _notify_step("execution", "completed", "✅ 修复操作完成", round_num=current_round)
                    else:
                        print(f"✗ Execution failed: {execution_result.error}")
                        _notify_step("execution", "error", f"❌ 执行失败: {execution_result.error}", round_num=current_round)

                    self._record_iteration(current_round, stage1_result, execution_result.__dict__, None, iteration_start)
                    # Loop continues to re-check the fixed area
            
            except Exception as e:
                print(f"✗ Iteration Error: {str(e)}")
                import traceback
                traceback.print_exc()
                break

        # =====================================================================
        # Pipeline Finished - Final Validation
        # =====================================================================
        total_time = time.time() - start_time

        print(f"\n{'=' * 80}")
        print("PIPELINE EXECUTION COMPLETED")
        print(f"{'=' * 80}")

        _notify_step("final_validation", "running", "🔄 正在进行最终验证...")
        final_validation = None
        converged = False

        # 无论是否因为 finish 结束，只要到了这里，都做一次最终检查
        diff_column = self.column_map.get("差值", "J")
        print(f"[Final Check] Validating full column {diff_column} for convergence confirmation...")
        try:
            final_validation = self.validator.check_convergence(
                workbook=workbook,
                column=diff_column,
                start_row=2
            )
            converged = final_validation["converged"]
        except Exception as e:
            print(f"Final validation failed: {e}")
            converged = False

        print(f"  Total Rounds: {current_round}")
        print(f"  Total Time: {total_time:.2f}s")
        print(f"  Converged: {'✓ YES' if converged else '✗ NO'}")

        if converged:
            _notify_step("final_validation", "completed", f"✅ 验证完成 - 已收敛 (共 {current_round} 轮)")
            # 🔥 发送明确的完成消息到前端
            _notify("token", f"\n\n✅ **Excel 工程试算已成功完成！**\n\n")
            _notify("token", f"- **收敛状态**: 已收敛 ✓\n")
            _notify("token", f"- **总轮次**: {current_round} 轮\n")
            _notify("token", f"- **总耗时**: {total_time:.1f} 秒\n")
            _notify("token", f"- **验证结果**: 所有值均在目标范围内\n")
        else:
            _notify_step("final_validation", "completed", f"⚠️ 验证完成 - 未收敛 (共 {current_round} 轮)")
            # 🔥 发送未收敛的提示消息
            _notify("token", f"\n\n⚠️ **Excel 工程试算已完成，但未能完全收敛**\n\n")
            _notify("token", f"- **收敛状态**: 未收敛\n")
            _notify("token", f"- **总轮次**: {current_round} 轮\n")
            _notify("token", f"- **总耗时**: {total_time:.1f} 秒\n")
            if final_validation and final_validation.get('invalid_rows'):
                invalid_count = len(final_validation['invalid_rows'])
                _notify("token", f"- **异常数据**: 仍有 {invalid_count} 行数据超出范围\n")

        summary_path = self._save_iteration_summary(
            total_rounds=current_round,
            converged=converged,
            total_time=total_time
        )
        print(f"  Summary saved to: {summary_path}")

        return {
            "success": True,
            "converged": converged,
            "final_validation": final_validation,
            "total_rounds": current_round,
            "history": self.iteration_history
        }

    def _record_iteration(
        self,
        round_num: int,
        stage1_result: dict,
        stage2_result: dict,
        validation_result: dict,
        start_time: float
    ):
        """Record iteration details"""
        iteration_time = time.time() - start_time

        record = {
            "round": round_num,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "execution_time": round(iteration_time, 2),
            "stage1": {
                "success": stage1_result.get("success", False),
                "action": stage1_result.get("action"),
                "skip_llm": stage1_result.get("skip_llm", False),
                "json_response": stage1_result.get("json_response"),
                "token_usage": stage1_result.get("token_usage")
            },
            "stage2": {
                "success": stage2_result.get("success", False) if stage2_result else False,
                "skipped": stage2_result.get("status") == "skipped" if stage2_result else False,
                "error": stage2_result.get("error") if stage2_result else None
            } if stage2_result else None
        }

        self.iteration_history.append(record)

    def _save_iteration_summary(
        self,
        total_rounds: int,
        converged: bool,
        total_time: float
    ) -> Path:
        """Save iteration summary to JSON"""
        summary_path = self.conversation_dir / "iteration_summary.json"

        summary = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "total_rounds": total_rounds,
            "converged": converged,
            "total_time": round(total_time, 2),
            "iterations": self.iteration_history
        }

        try:
            with open(summary_path, 'w', encoding='utf-8') as f:
                json.dump(summary, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Warning: Failed to save summary: {e}")

        return summary_path


def main():
    """Demo usage"""
    print("Iterative Excel Automation Pipeline Demo")
    
    workspace = Path(__file__).parent / "test_space"
    workspace.mkdir(exist_ok=True)
    
    excel_file = workspace / "test.xlsx"

    if not excel_file.exists():
        print(f"ERROR: Excel file not found: {excel_file}")
        return

    # Create pipeline
    conv_dir = Path(__file__).parent / "conv_his"
    pipeline = IterativeExcelPipeline(
        workspace_dir=workspace,
        conversation_dir=conv_dir
    )

    api_key = os.environ.get('OPENAI_API_KEY')

    # Run iterative pipeline
    result = pipeline.run_iterative_pipeline(
        excel_file_path=excel_file,
        max_iterations=100,
        llm_model="gpt-5.1",
        api_keys={"openai": api_key}
    )

    # Show final results
    print("\n" + "=" * 80)
    print("FINAL RESULTS")
    print("=" * 80)

    if result["success"]:
        if result["converged"]:
            print(f"✓ SUCCESS: Converged after {result['total_rounds']} rounds")
        else:
            print(f"✗ Did not converge after {result['total_rounds']} rounds")
            if result.get('final_validation'):
                print(f"  Invalid Rows: {result['final_validation'].get('invalid_rows')}")
    else:
        print(f"✗ FAILED: {result.get('error')}")

    print("=" * 80)


if __name__ == "__main__":
    main()