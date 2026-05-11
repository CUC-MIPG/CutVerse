from .useit_loop_async_langchain import useit_loop_async_langchain

# 向后兼容：旧的 useit_loop 别名指向新的 async langchain 版本
useit_loop = useit_loop_async_langchain

# ==================== V2 架构（新） ====================
# V2 架构使用 FlowProcessor.step() 方法，无需额外导入
# 使用方式：
#   from useit_ai_run.workflow_management import FlowProcessor
#   async for event in flow_processor.step(...):
#       ...

__all__ = [
    # 旧接口（保持兼容）
    "useit_loop_async_langchain",
    "useit_loop",
]
