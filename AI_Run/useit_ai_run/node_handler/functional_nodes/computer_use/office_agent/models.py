"""
Office Agent - 通用数据模型定义

所有 Office 应用（Word、Excel、PPT）共享的数据结构。
应用特定的 Snapshot 结构由各应用模块自行定义。
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Protocol, runtime_checkable
from enum import Enum


# ==================== 1. 枚举定义 ====================

class ActionType(str, Enum):
    """Office 动作类型"""
    EXECUTE_CODE = "execute_code"  # 执行 PowerShell/Python 代码
    STOP = "stop"  # 任务完成


class OfficeAppType(str, Enum):
    """Office 应用类型"""
    WORD = "word"
    EXCEL = "excel"
    POWERPOINT = "ppt"
    OUTLOOK = "outlook"  # 预留


# ==================== 2. Snapshot Protocol ====================

@runtime_checkable
class BaseSnapshot(Protocol):
    """
    Office 应用快照的基础协议
    
    所有应用的 Snapshot 都必须实现这些方法。
    具体的 Snapshot 结构由各应用模块定义。
    """
    
    @property
    def has_data(self) -> bool:
        """是否有有效数据"""
        ...
    
    @property
    def screenshot(self) -> Optional[str]:
        """base64 编码的截图（可选）"""
        ...
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        ...
    
    def to_context_format(self, max_items: int = 50, max_text_length: int = 200) -> str:
        """
        转换为 LLM 可用的文本格式
        
        Args:
            max_items: 最大条目数（段落/单元格/形状等）
            max_text_length: 文本最大长度
        
        Returns:
            格式化的文本描述
        """
        ...


# ==================== 3. Planner 输出 ====================

@dataclass
class PlannerOutput:
    """
    Planner 的输出 - 高层次的动作规划
    
    采用 <thinking> + JSON 混合格式：
    - thinking: 自由推理过程
    - next_action: 下一步动作（"execute_code" 或 "stop"）
    - title: 简短标题用于 UI
    - code: 可执行代码
    - is_milestone_completed: 任务是否完成
    """
    thinking: str = ""
    next_action: str = ""
    title: Optional[str] = None
    code: Optional[str] = None
    language: str = "PowerShell"
    is_milestone_completed: bool = False
    completion_summary: Optional[str] = None
    
    # execute_script / read_file 相关字段
    script_path: Optional[str] = None
    parameters: Optional[Dict[str, Any]] = None
    file_path: Optional[str] = None
    
    # 兼容旧字段
    observation: str = ""
    reasoning: str = ""

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "Thinking": self.thinking,
            "Action": self.next_action,
            "Title": self.title or self._generate_title(),
            "MilestoneCompleted": self.is_milestone_completed,
            "node_completion_summary": self.completion_summary,
            "Observation": self.observation,
            "Reasoning": self.reasoning,
        }
        if self.code:
            result["Code"] = self.code
            result["Language"] = self.language
        if self.script_path:
            result["ScriptPath"] = self.script_path
        if self.parameters:
            result["Parameters"] = self.parameters
        if self.file_path:
            result["FilePath"] = self.file_path
        return result
    
    def _generate_title(self) -> str:
        """从 Action 生成简短标题"""
        if not self.next_action:
            return "Task completed" if self.is_milestone_completed else ""
        action = self.next_action.strip()
        if len(action) > 50:
            return action[:47] + "..."
        return action

    @classmethod
    def from_dict(cls, data: Dict[str, Any], thinking: str = "") -> "PlannerOutput":
        """从 JSON 字典创建 PlannerOutput"""
        return cls(
            thinking=thinking or data.get("Thinking", ""),
            next_action=data.get("Action", ""),
            title=data.get("Title"),
            code=data.get("Code"),
            language=data.get("Language", "PowerShell"),
            is_milestone_completed=data.get("MilestoneCompleted", False),
            completion_summary=data.get("node_completion_summary"),
            script_path=data.get("ScriptPath"),
            parameters=data.get("Parameters"),
            file_path=data.get("FilePath"),
            observation=data.get("Observation", ""),
            reasoning=data.get("Reasoning", ""),
        )


# ==================== 4. Office 动作 ====================

@dataclass
class OfficeAction:
    """
    Office 动作 - 执行的代码或停止信号
    
    通用于所有 Office 应用。
    """
    action_type: ActionType
    code: Optional[str] = None
    language: str = "PowerShell"

    def to_dict(self) -> Dict[str, Any]:
        result = {"type": self.action_type.value}
        if self.action_type == ActionType.EXECUTE_CODE:
            result["code"] = self.code
            result["language"] = self.language
        return result

    @classmethod
    def execute_code(cls, code: str, language: str = "PowerShell") -> "OfficeAction":
        """创建代码执行动作"""
        return cls(
            action_type=ActionType.EXECUTE_CODE,
            code=code,
            language=language,
        )

    @classmethod
    def stop(cls) -> "OfficeAction":
        """创建停止动作"""
        return cls(action_type=ActionType.STOP)


# ==================== 5. Agent 步骤结果 ====================

@dataclass
class AgentStep:
    """
    Agent 单步执行的完整结果
    """
    planner_output: PlannerOutput
    action: Optional[OfficeAction] = None
    reasoning_text: str = ""
    token_usage: Dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None

    @property
    def is_completed(self) -> bool:
        """任务是否完成"""
        return self.planner_output.is_milestone_completed

    def to_dict(self) -> Dict[str, Any]:
        return {
            "planner": self.planner_output.to_dict(),
            "action": self.action.to_dict() if self.action else None,
            "reasoning": self.reasoning_text,
            "token_usage": self.token_usage,
            "is_completed": self.is_completed,
            "error": self.error,
        }


# ==================== 6. Agent 上下文 ====================

@dataclass
class AgentContext:
    """
    Agent 上下文 - 包含决策所需的所有信息

    泛型化设计，snapshot 类型由具体应用决定。
    """
    user_goal: str                         # 用户输入的宏观目标
    node_instruction: str                  # 当前节点的具体指令
    current_snapshot: Optional[Any] = None # 具体类型由应用决定 (DocumentSnapshot, SheetSnapshot, etc.)
    history_md: str = ""                   # 工作流进度
    history: List[Dict[str, Any]] = field(default_factory=list)  # 动作历史
    attached_files_content: str = ""       # 附件文件内容（已格式化）
    additional_context: str = ""           # 项目目录结构等额外上下文
    skills_prompt: str = ""                # Skills prompt（只包含 SKILL.md）
    last_execution_output: str = ""        # 上一步脚本/代码的 stdout 输出

    def to_prompt(self, app_type: OfficeAppType = OfficeAppType.WORD) -> str:
        """
        转换为 Planner 的 prompt
        
        Args:
            app_type: 应用类型，用于生成应用特定的提示
        """
        lines = []
        
        # 1. 用户的宏观目标
        if self.user_goal:
            lines.append("## User's Overall Goal (Context Only)")
            lines.append(f"The user wants to: {self.user_goal}")
            lines.append("Note: This is the user's high-level goal. Your task is to complete the CURRENT NODE only.")
            lines.append("")
        
        # 2. 当前节点指令
        lines.append("## Current Node Instruction (YOUR GOAL)")
        if self.node_instruction:
            lines.append(self.node_instruction)
        else:
            lines.append(self.user_goal or "(No instruction provided)")
        lines.append("")
        
        # 3. 当前应用状态
        app_name = app_type.value.title()
        lines.append(f"## Current {app_name} State")
        if self.current_snapshot and hasattr(self.current_snapshot, 'to_context_format'):
            lines.append(self.current_snapshot.to_context_format())
        elif self.current_snapshot and hasattr(self.current_snapshot, 'has_data'):
            if self.current_snapshot.has_data:
                lines.append(str(self.current_snapshot.to_dict()))
            else:
                lines.append(f"No {app_name} data available. The application may not be open.")
        else:
            lines.append(f"No {app_name} data available. The application may not be open.")
        lines.append("")
        
        # 4. 项目目录结构（additional_context）
        if self.additional_context:
            lines.append("## Project Context")
            lines.append("The following shows the project directory structure and available files:")
            lines.append("```")
            lines.append(self.additional_context)
            lines.append("```")
            lines.append("")
        
        # 5. 附件文件内容
        if self.attached_files_content:
            lines.append(self.attached_files_content)
            lines.append("")
        
        # 6. 上一步执行输出
        if self.last_execution_output:
            lines.append("## Previous Step Execution Output")
            lines.append("The following is the stdout output from the last executed script/code:")
            lines.append("```")
            lines.append(self.last_execution_output)
            lines.append("```")
            lines.append("**IMPORTANT: Read this output carefully. If it contains structured data (e.g. JSON with status, row numbers, values), use it to decide your next action.**")
            lines.append("")

        # 7. 工作流进度
        if self.history_md:
            lines.append("## Workflow Progress")
            lines.append("The workflow below shows the overall plan. Your task is to complete the current node marked with [-->].")
            lines.append(self.history_md)
            lines.append("")

        return "\n".join(lines)


# ==================== 7. 流式事件类型 ====================

@dataclass
class ReasoningDeltaEvent:
    """推理过程的增量输出"""
    content: str
    source: str = "planner"  # "planner" or "actor"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "reasoning_delta",
            "content": self.content,
            "source": self.source,
        }


@dataclass
class PlanCompleteEvent:
    """Planner 规划完成事件"""
    planner_output: PlannerOutput

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "plan_complete",
            "content": self.planner_output.to_dict(),
        }


@dataclass
class ActionEvent:
    """Actor 生成动作事件"""
    action: OfficeAction

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "action",
            "action": self.action.to_dict(),
        }


@dataclass
class StepCompleteEvent:
    """单步执行完成事件"""
    step: AgentStep

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "step_complete",
            "content": self.step.to_dict(),
        }


@dataclass
class ErrorEvent:
    """错误事件"""
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "error",
            "content": self.message,
        }
