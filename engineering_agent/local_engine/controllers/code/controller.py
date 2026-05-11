"""
通用代码执行控制器
用于执行动态生成的 Python 代码，并捕获输出和结果。
"""
import sys
import io
import traceback
import contextlib
from typing import Dict, Any, Optional

class CodeController:
    """
    通用代码执行器
    维护一个执行上下文（全局变量），允许连续执行代码片段。
    """
    
    def __init__(self):
        """初始化代码执行器"""
        # 执行上下文，用于保持变量状态
        # 预先导入一些常用库
        self.context: Dict[str, Any] = {
            "print": print, # 初始 print，会被覆盖但保留引用
            "__name__": "__main__"
        }
        self._import_defaults()

    def _import_defaults(self):
        """导入默认的常用库到上下文中"""
        try:
            import math
            import json
            import os
            import datetime
            
            self.context.update({
                "math": math,
                "json": json,
                "os": os,
                "datetime": datetime,
            })
        except ImportError:
            pass

    def execute(self, code: str, reset_context: bool = False) -> Dict[str, Any]:
        """
        执行 Python 代码字符串
        
        Args:
            code: 要执行的 Python 代码
            reset_context: 是否重置上下文（清除之前的变量）
            
        Returns:
            Dict 包含:
            - success: bool
            - output: str (标准输出捕获的内容)
            - error: str (如果出错，错误信息)
            - result: Any (最后表达式的值，如果适用 - 暂未实现复杂AST分析，主要靠副作用)
        """
        if reset_context:
            self.context = {"__name__": "__main__"}
            self._import_defaults()
            
        # 捕获标准输出
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        
        success = False
        error_msg = None
        result = None
        
        # 准备代码环境
        # 确保代码没有缩进问题（简单的去缩进处理可能需要，但这里假设输入是整块代码）
        
        try:
            with contextlib.redirect_stdout(stdout_capture), contextlib.redirect_stderr(stderr_capture):
                # exec 执行代码
                # 注意：exec 默认返回 None。如果想要最后一行表达式的值，需要额外的 AST 处理，
                # 这里暂时只关注代码执行的副作用（打印、变量修改等）
                exec(code, self.context)
            
            success = True
            
        except Exception:
            # 获取详细的堆栈跟踪
            error_msg = traceback.format_exc()
            success = False
            
        output = stdout_capture.getvalue()
        error_output = stderr_capture.getvalue()
        
        if error_output:
            # 如果有 stderr 输出，也拼接到 output 或者 error 中
            if error_msg:
                error_msg += "\nStderr:\n" + error_output
            else:
                # 有些库可能会写 stderr 但不抛出异常
                output += "\n[Stderr]\n" + error_output

        return {
            "success": success,
            "output": output,
            "error": error_msg,
            "context_keys": list(self.context.keys()) # 返回当前的变量名列表供调试
        }

    def get_variable(self, name: str) -> Any:
        """获取上下文中变量的值"""
        return self.context.get(name)

    def set_variable(self, name: str, value: Any):
        """设置上下文中的变量"""
        self.context[name] = value

    def clear_context(self):
        """清空上下文"""
        self.context = {"__name__": "__main__"}
        self._import_defaults()

