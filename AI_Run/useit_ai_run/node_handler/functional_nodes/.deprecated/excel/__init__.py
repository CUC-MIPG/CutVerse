"""
excel_node_backend

后端（AI Planner）参考实现：
- 只做 planning：SheetSnapshot + 用户指令 => operation_intent + generated_code
- 不读取 Excel 文件、不执行脚本、不处理前后端调用方式
"""

from .main import plan_excel_sheet, PlanningRequest, PlanningResult

__all__ = ["plan_excel_sheet", "PlanningRequest", "PlanningResult"]



