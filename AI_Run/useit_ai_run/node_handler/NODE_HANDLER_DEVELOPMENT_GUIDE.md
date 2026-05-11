# Node Handler 开发手册

本文档是开发新 Node Handler 的完整指南。以 `gui_v2` 模块为参考模板，详细说明如何开发一个带有 **Planner-Actor 架构** 的复杂节点处理器。

> **适用场景**：需要 LLM 进行规划和执行的智能节点（如 Computer Use、文档处理、数据分析等）

---

## 目录

1. [架构概述](#1-架构概述)
2. [开发前准备](#2-开发前准备)
3. [核心组件开发](#3-核心组件开发)
   - [3.1 数据模型 (models.py)](#31-数据模型-modelspy)
   - [3.2 Planner 开发](#32-planner-开发)
   - [3.3 Actor 开发](#33-actor-开发)
   - [3.4 可选组件](#34-可选组件)
4. [Agent 开发](#4-agent-开发)
5. [Handler 开发](#5-handler-开发)
6. [注册与集成](#6-注册与集成)
7. [事件流规范](#7-事件流规范)
8. [工具类复用](#8-工具类复用)
9. [测试指南](#9-测试指南)
10. [完整示例](#10-完整示例)
11. [Checklist](#11-checklist)

---

## 1. 架构概述

### 1.1 分层架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        FlowProcessor                             │
│                    (工作流引擎，调用 Handler)                       │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Handler (handler_v2.py)                     │
│  职责：                                                           │
│  - 实现 BaseNodeHandlerV2 接口                                    │
│  - 接收 NodeContext，转换为 Agent 需要的格式                        │
│  - 调用 Agent，转换并转发事件流                                     │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Agent (agent.py)                          │
│  职责：                                                           │
│  - 协调 Planner 和 Actor                                         │
│  - 管理执行流程（规划 → 执行）                                      │
│  - 提供流式/非流式接口                                             │
└─────────────────────────────────────────────────────────────────┘
                                │
                ┌───────────────┼───────────────┐
                ▼               ▼               ▼
┌───────────────────┐ ┌───────────────────┐ ┌───────────────────┐
│      Planner      │ │       Actor       │ │  可选组件          │
│   (core/planner)  │ │   (core/actor)    │ │ (IntentRefiner等) │
│                   │ │                   │ │                   │
│ 负责"思考"：       │ │ 负责"执行"：       │ │ 负责"增强"：       │
│ - 观察当前状态    │ │ - 接收指令        │ │ - 意图细化        │
│ - 分析任务        │ │ - 生成具体动作    │ │ - 摘要生成        │
│ - 决定下一步      │ │ - 返回执行结果    │ │                   │
└───────────────────┘ └───────────────────┘ └───────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                     VLMClient (utils/llm_client)                 │
│  职责：                                                           │
│  - 统一的 LLM 调用封装                                            │
│  - 支持多模态（图文）                                              │
│  - 支持流式输出                                                   │
│  - 自动选择 API Key                                              │
└─────────────────────────────────────────────────────────────────┘
```

### 1.2 各层职责

| 层级 | 文件 | 职责 | 输入 | 输出 |
|------|------|------|------|------|
| **Handler** | `handler_v2.py` | 与 FlowProcessor 交互 | `NodeContext` | 事件流 `AsyncGenerator` |
| **Agent** | `agent.py` | 协调 Planner 和 Actor | 内部 `NodeContext` + 截图 | `AgentStep` |
| **Planner** | `core/planner.py` | 高层次规划 | 截图 + 任务描述 | `PlannerOutput` |
| **Actor** | `core/actor.py` | 低层次执行 | 指令 + 截图 | `Action` |
| **Models** | `models.py` | 数据结构定义 | - | - |

### 1.3 数据流

```
FlowProcessor
    │
    │ NodeContext (V2)
    ▼
Handler
    │
    │ 转换为内部 NodeContext
    ▼
Agent.step_streaming()
    │
    ├──► Planner.plan_streaming()
    │        │
    │        │ PlannerOutput
    │        │ (observation, reasoning, next_action, is_completed)
    │        ▼
    │    如果 is_completed=true → 返回完成
    │
    └──► Actor.act()
             │
             │ Action
             │ (type, x, y, text, key, ...)
             ▼
         返回 AgentStep
```

---

## 2. 开发前准备

### 2.1 确定节点类型

首先确定你的节点类型名称，遵循命名规范：

```
{category}-{subcategory}
```

示例：
- `computer-use-gui` - GUI 操作
- `computer-use-excel` - Excel 操作
- `tool-use` - 工具使用
- `browser-use` - 浏览器使用

### 2.2 创建目录结构

```bash
mkdir -p useit_ai_run/node_handler/functional_nodes/{category}/{node_name}
cd useit_ai_run/node_handler/functional_nodes/{category}/{node_name}

# 创建基本文件
touch __init__.py
touch models.py
touch agent.py
touch handler_v2.py

# 创建子目录
mkdir -p core utils prompts
touch core/__init__.py core/planner.py core/actor.py
touch utils/__init__.py
touch prompts/__init__.py
```

完整目录结构：

```
{node_name}/
├── __init__.py          # 导出公共接口
├── models.py            # 数据模型定义
├── agent.py             # Agent 实现
├── handler.py           # Handler 实现
├── core/
│   ├── __init__.py
│   ├── planner.py       # Planner 实现
│   ├── actor.py         # Actor 实现
│   └── intent_refiner.py # 可选：意图细化器
├── utils/
│   ├── __init__.py
│   └── ...              # 工具函数
└── prompts/
    └── __init__.py      # Prompt 模板（可选）
```

---

## 3. 核心组件开发

### 3.1 数据模型 (models.py)

数据模型是所有组件的**单一真相来源**，定义输入输出格式。

```python
"""
{NodeName} - 数据模型定义
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from enum import Enum


# ==================== 1. 动作类型枚举 ====================

class ActionType(str, Enum):
    """定义所有支持的动作类型"""
    ACTION_A = "action_a"
    ACTION_B = "action_b"
    # ... 根据你的节点类型定义
    STOP = "stop"  # 任务完成标记（必须）


# ==================== 2. 动作输出 ====================

@dataclass
class Action:
    """
    Actor 的输出 - 具体的执行动作
    
    根据你的节点类型定义字段。
    """
    action_type: ActionType
    # 根据需要添加字段
    param1: Optional[str] = None
    param2: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式（用于序列化）"""
        result = {"type": self.action_type.value}
        if self.param1:
            result["param1"] = self.param1
        if self.param2 is not None:
            result["param2"] = self.param2
        return result
    
    @classmethod
    def stop(cls) -> "Action":
        """创建停止动作"""
        return cls(action_type=ActionType.STOP)


# ==================== 3. Planner 输出 ====================

@dataclass
class PlannerOutput:
    """
    Planner 的输出 - 高层次的规划结果
    """
    observation: str              # 对当前状态的观察
    reasoning: str                # 推理过程
    next_action: str              # 下一步动作的自然语言描述
    is_completed: bool = False    # 任务是否完成
    completion_summary: Optional[str] = None  # 完成时的摘要
    
    # 可选：步骤追踪
    current_step: int = 1
    step_explanation: str = ""
    expectation: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "Observation": self.observation,
            "Reasoning": self.reasoning,
            "Action": self.next_action,
            "MilestoneCompleted": self.is_completed,
            "Current Step": self.current_step,
            "Current Step Reason": self.step_explanation,
            "Expectation": self.expectation,
            "node_completion_summary": self.completion_summary,
        }


# ==================== 4. Agent 步骤结果 ====================

@dataclass
class AgentStep:
    """
    Agent 单步执行的完整结果
    """
    planner_output: PlannerOutput
    action: Optional[Action] = None
    reasoning_text: str = ""
    token_usage: Dict[str, int] = field(default_factory=dict)
    error: Optional[str] = None
    
    @property
    def is_completed(self) -> bool:
        """任务是否完成"""
        return self.planner_output.is_completed
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "planner": self.planner_output.to_dict(),
            "action": self.action.to_dict() if self.action else None,
            "reasoning": self.reasoning_text,
            "token_usage": self.token_usage,
            "is_completed": self.is_completed,
            "error": self.error,
        }


# ==================== 5. 节点上下文 ====================

@dataclass
class NodeContext:
    """
    Agent 需要的上下文信息
    """
    node_id: str
    task_description: str           # 整体任务描述
    objective: str                  # 当前目标
    guidance_steps: List[str] = field(default_factory=list)
    history_md: str = ""            # 历史记录
    loop_context: Optional[Dict[str, Any]] = None
    knowledge_context: str = ""     # 外部知识


# ==================== 6. 流式事件类型 ====================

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
    action: Action
    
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
```

---

### 3.2 Planner 开发

Planner 负责**高层次规划**，决定"做什么"。

**文件**: `core/planner.py`

```python
"""
{NodeName} - Planner 核心逻辑

Planner 负责"思考"：
1. 观察当前状态
2. 结合任务目标和指导步骤
3. 决定下一步应该做什么（自然语言描述）
"""

import json
import os
from typing import Dict, Any, Optional, AsyncGenerator, List

from ..models import PlannerOutput, ReasoningDeltaEvent, PlanCompleteEvent
from useit_ai_run.utils.logger_utils import LoggerUtils

# 复用 gui_v2 的 VLMClient（推荐）
from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.utils.llm_client import (
    VLMClient, LLMConfig
)


# ==================== Prompt 模板 ====================

PLANNER_SYSTEM_PROMPT = """You are a helpful planning assistant for {task_type} tasks.

Your job is to:
1. Observe the current state
2. Follow the guidance steps to plan the next action
3. Output a JSON response with your observation, reasoning, and planned action

Output JSON responses in the exact format specified."""


PLANNER_USER_PROMPT = """Overall Task: {task_description}

History:
{history_md}

Current Objective: {objective}

Guidance Steps:
{guidance_steps}

Output Format:
{{
    "Observation": str,  // Current state observation
    "Reasoning": str,    // Your reasoning process
    "Action": str | null,  // Next action description OR null if completed
    "MilestoneCompleted": bool  // True ONLY if objective is already achieved
}}

**CRITICAL RULES:**
- MilestoneCompleted = true AND Action = null: Task is done, no action needed
- MilestoneCompleted = false AND Action = "...": Action needed to progress
- NEVER set MilestoneCompleted = true while providing an Action

Now analyze and plan:"""


class Planner:
    """
    Planner - 高层次任务规划
    """
    
    def __init__(
        self,
        model: str = "gemini-3-flash-preview",
        api_keys: Optional[Dict[str, str]] = None,
        max_tokens: int = 2048,
        temperature: float = 0.0,
        node_id: str = "",
    ):
        self.logger = LoggerUtils(component_name="Planner")
        self.node_id = node_id
        
        config = LLMConfig(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            role="planner",
            node_id=node_id,
        )
        self.vlm = VLMClient(config=config, api_keys=api_keys, logger=self.logger)
    
    def set_node_id(self, node_id: str):
        """更新节点 ID"""
        self.node_id = node_id
        self.vlm.config.node_id = node_id
    
    async def plan(
        self,
        task_description: str,
        objective: str,
        guidance_steps: List[str],
        history_md: str = "",
        screenshot_path: Optional[str] = None,  # 如果需要视觉输入
        log_dir: Optional[str] = None,
    ) -> PlannerOutput:
        """非流式规划"""
        
        user_prompt = self._build_prompt(
            task_description=task_description,
            objective=objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
        )
        
        response = await self.vlm.call(
            prompt=user_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT.format(task_type="your task type"),
            screenshot_path=screenshot_path,
            log_dir=log_dir,
        )
        
        return self._parse_response(response["content"])
    
    async def plan_streaming(
        self,
        task_description: str,
        objective: str,
        guidance_steps: List[str],
        history_md: str = "",
        screenshot_path: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式规划"""
        
        user_prompt = self._build_prompt(
            task_description=task_description,
            objective=objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
        )
        
        full_content = ""
        
        async for chunk in self.vlm.stream(
            prompt=user_prompt,
            system_prompt=PLANNER_SYSTEM_PROMPT.format(task_type="your task type"),
            screenshot_path=screenshot_path,
            log_dir=log_dir,
        ):
            if chunk["type"] == "delta":
                content = chunk["content"]
                if isinstance(content, list):
                    content = "".join(str(c) for c in content)
                full_content += content
                yield ReasoningDeltaEvent(content=content, source="planner").to_dict()
                
            elif chunk["type"] == "complete":
                planner_output = self._parse_response(full_content)
                yield PlanCompleteEvent(planner_output=planner_output).to_dict()
                
            elif chunk["type"] == "error":
                yield {"type": "error", "content": chunk["content"]}
    
    def _build_prompt(
        self,
        task_description: str,
        objective: str,
        guidance_steps: List[str],
        history_md: str,
    ) -> str:
        """构建用户提示"""
        
        if guidance_steps:
            steps_str = "\n".join([f"Step {i+1}: {step}" for i, step in enumerate(guidance_steps)])
        else:
            steps_str = "No guidance steps. Use your best judgment."
        
        return PLANNER_USER_PROMPT.format(
            task_description=task_description or "Complete the task",
            history_md=history_md or "No previous actions.",
            objective=objective,
            guidance_steps=steps_str,
        )
    
    def _parse_response(self, response: str) -> PlannerOutput:
        """解析 LLM 响应"""
        try:
            parsed = self._extract_json(response)
            
            return PlannerOutput(
                observation=parsed.get("Observation", ""),
                reasoning=parsed.get("Reasoning", ""),
                next_action=parsed.get("Action") or "",
                is_completed=parsed.get("MilestoneCompleted", False),
            )
            
        except Exception as e:
            self.logger.logger.error(f"解析 Planner 响应失败: {e}")
            return PlannerOutput(
                observation="Failed to parse response",
                reasoning=str(e),
                next_action="",
                is_completed=False,
            )
    
    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从文本中提取 JSON"""
        text = text.strip()
        
        # 直接尝试解析
        if text.startswith("{"):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        
        # 尝试从 ```json 块中提取
        import re
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # 尝试提取第一个 { 到最后一个 }
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        
        raise ValueError(f"无法从响应中提取 JSON: {text[:200]}...")
```

---

### 3.3 Actor 开发

Actor 负责**低层次执行**，决定"怎么做"。

**文件**: `core/actor.py`

```python
"""
{NodeName} - Actor 核心逻辑

Actor 负责"执行"：
1. 接收 Planner 的自然语言指令
2. 生成具体的执行动作
"""

import json
import os
from typing import Dict, Any, Optional, AsyncGenerator

from ..models import Action, ActionType, ReasoningDeltaEvent, ActionEvent
from useit_ai_run.utils.logger_utils import LoggerUtils

# 复用 gui_v2 的 VLMClient
from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.utils.llm_client import (
    VLMClient, LLMConfig
)


# ==================== Prompt 模板 ====================

ACTOR_SYSTEM_PROMPT = """You are a helpful assistant for executing {task_type} tasks.

Available actions:
{action_space}

Generate the action in JSON format. Do not output any other text."""


ACTOR_USER_PROMPT = """Instruction: {instruction}

Output Format (JSON only):
{{
    "reasoning": str,  // Brief explanation
    "action": {{
        "type": str,   // Action type
        // ... other parameters based on action type
    }}
}}

Generate the action:"""


class Actor:
    """
    Actor - 低层次动作执行
    """
    
    def __init__(
        self,
        model: str = "gemini-3-flash-preview",
        api_keys: Optional[Dict[str, str]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        node_id: str = "",
        action_space: str = "",  # 定义可用的动作空间
    ):
        self.logger = LoggerUtils(component_name="Actor")
        self.node_id = node_id
        self.action_space = action_space
        
        config = LLMConfig(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            role="actor",
            node_id=node_id,
        )
        self.vlm = VLMClient(config=config, api_keys=api_keys, logger=self.logger)
    
    def set_node_id(self, node_id: str):
        """更新节点 ID"""
        self.node_id = node_id
        self.vlm.config.node_id = node_id
    
    async def act(
        self,
        instruction: str,
        screenshot_path: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> tuple[Action, str, Dict[str, int]]:
        """
        非流式执行
        
        Returns:
            (Action, reasoning_text, token_usage)
        """
        system_prompt = ACTOR_SYSTEM_PROMPT.format(
            task_type="your task type",
            action_space=self.action_space,
        )
        user_prompt = ACTOR_USER_PROMPT.format(instruction=instruction)
        
        response = await self.vlm.call(
            prompt=user_prompt,
            system_prompt=system_prompt,
            screenshot_path=screenshot_path,
            log_dir=log_dir,
        )
        
        action, reasoning, error = self._parse_response(response["content"])
        
        if error:
            raise ValueError(f"Actor 解析失败: {error}")
        
        return action, reasoning, response.get("token_usage", {})
    
    async def act_streaming(
        self,
        instruction: str,
        screenshot_path: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式执行"""
        
        system_prompt = ACTOR_SYSTEM_PROMPT.format(
            task_type="your task type",
            action_space=self.action_space,
        )
        user_prompt = ACTOR_USER_PROMPT.format(instruction=instruction)
        
        full_content = ""
        
        async for chunk in self.vlm.stream(
            prompt=user_prompt,
            system_prompt=system_prompt,
            screenshot_path=screenshot_path,
            log_dir=log_dir,
        ):
            if chunk["type"] == "delta":
                content = chunk["content"]
                if isinstance(content, list):
                    content = "".join(str(c) for c in content)
                full_content += content
                yield ReasoningDeltaEvent(content=content, source="actor").to_dict()
                
            elif chunk["type"] == "complete":
                action, reasoning, error = self._parse_response(full_content)
                
                if error:
                    yield {"type": "error", "content": f"Actor 解析失败: {error}"}
                    return
                
                yield ActionEvent(action=action).to_dict()
                yield {
                    "type": "actor_complete",
                    "action": action.to_dict(),
                    "reasoning": reasoning,
                    "token_usage": chunk.get("token_usage", {}),
                }
                
            elif chunk["type"] == "error":
                yield {"type": "error", "content": chunk["content"]}
    
    def _parse_response(self, response: str) -> tuple[Action, str, Optional[str]]:
        """
        解析 LLM 响应
        
        Returns:
            (Action, reasoning, error_message)
        """
        try:
            parsed = self._extract_json(response)
            
            reasoning = parsed.get("reasoning", "")
            action_dict = parsed.get("action", {})
            
            if not action_dict:
                return Action.stop(), reasoning, f"响应中缺少 action 字段"
            
            action_type_str = action_dict.get("type", "").lower()
            
            if not action_type_str:
                return Action.stop(), reasoning, f"action 中缺少 type 字段"
            
            try:
                action_type = ActionType(action_type_str)
            except ValueError:
                return Action.stop(), reasoning, f"未知动作类型: {action_type_str}"
            
            # 根据你的 Action 类定义解析其他字段
            action = Action(
                action_type=action_type,
                param1=action_dict.get("param1"),
                param2=action_dict.get("param2"),
            )
            
            return action, reasoning, None
            
        except Exception as e:
            self.logger.logger.error(f"解析 Actor 响应失败: {e}")
            return Action.stop(), f"Parse error: {e}", str(e)
    
    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从文本中提取 JSON（与 Planner 相同）"""
        text = text.strip()
        
        if text.startswith("{"):
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                pass
        
        import re
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        
        raise ValueError(f"无法从响应中提取 JSON: {text[:200]}...")
```

---

### 3.4 可选组件

#### IntentRefiner（意图细化器）

用于循环场景，将笼统的描述细化为具体的目的。

```python
# 参考 gui_v2/core/intent_refiner.py
# 主要用于：
# - 循环中的里程碑需要根据当前迭代生成不同的目的
# - 需要结合历史动作和当前状态来细化任务描述
```

#### CompletionSummarizer（完成摘要生成器）

当任务完成时，生成一句话摘要。

```python
# 参考 gui_v2/core/intent_refiner.py 中的 CompletionSummarizer 类
```

---

## 4. Agent 开发

Agent 是 Planner 和 Actor 的协调者。

**文件**: `agent.py`

```python
"""
{NodeName} - Agent 主流程

Agent 是 Planner 和 Actor 的协调者：
1. 接收任务上下文
2. 调用 Planner 进行规划
3. 如果任务未完成，调用 Actor 执行
4. 返回执行结果
"""

from typing import Dict, Any, Optional, AsyncGenerator, List

from .models import (
    NodeContext,
    AgentStep,
    PlannerOutput,
    Action,
    ReasoningDeltaEvent,
    PlanCompleteEvent,
    ActionEvent,
    StepCompleteEvent,
    ErrorEvent,
)
from .core.planner import Planner
from .core.actor import Actor
from useit_ai_run.utils.logger_utils import LoggerUtils


class MyAgent:
    """
    Agent - 节点的核心实现
    """
    
    def __init__(
        self,
        planner_model: str = "gemini-3-flash-preview",
        actor_model: str = "gemini-3-flash-preview",
        api_keys: Optional[Dict[str, str]] = None,
        node_id: str = "",
        actor_streaming: bool = False,
    ):
        self.logger = LoggerUtils(component_name="MyAgent")
        self.api_keys = api_keys
        self.node_id = node_id
        self.actor_streaming = actor_streaming
        
        # 初始化 Planner
        self.planner = Planner(
            model=planner_model,
            api_keys=api_keys,
            node_id=node_id,
        )
        
        # 初始化 Actor
        self.actor = Actor(
            model=actor_model,
            api_keys=api_keys,
            node_id=node_id,
            action_space=self._get_action_space(),
        )
    
    def _get_action_space(self) -> str:
        """定义 Actor 可用的动作空间"""
        return """- action_a(param1): Description of action A
- action_b(param1, param2): Description of action B
- stop(): Indicate task completion"""
    
    def set_node_id(self, node_id: str):
        """更新节点 ID"""
        self.node_id = node_id
        self.planner.set_node_id(node_id)
        self.actor.set_node_id(node_id)
    
    async def step(
        self,
        context: NodeContext,
        screenshot_path: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> AgentStep:
        """执行单步（非流式）"""
        
        self.logger.logger.info(f"[Agent] 开始执行 - Node: {context.node_id}")
        
        total_token_usage: Dict[str, int] = {}
        
        try:
            # Step 1: Planner 规划
            planner_output = await self.planner.plan(
                task_description=context.task_description,
                objective=context.objective,
                guidance_steps=context.guidance_steps,
                history_md=context.history_md,
                screenshot_path=screenshot_path,
                log_dir=log_dir,
            )
            
            # 如果任务已完成
            if planner_output.is_completed:
                return AgentStep(
                    planner_output=planner_output,
                    action=Action.stop(),
                    reasoning_text="Task completed",
                    token_usage=total_token_usage,
                )
            
            # Step 2: Actor 执行
            action, actor_reasoning, actor_tokens = await self.actor.act(
                instruction=planner_output.next_action,
                screenshot_path=screenshot_path,
                log_dir=log_dir,
            )
            
            # 合并 token 使用
            for model, tokens in actor_tokens.items():
                total_token_usage[model] = total_token_usage.get(model, 0) + tokens
            
            return AgentStep(
                planner_output=planner_output,
                action=action,
                reasoning_text=actor_reasoning,
                token_usage=total_token_usage,
            )
            
        except Exception as e:
            self.logger.logger.error(f"[Agent] 执行失败: {e}")
            return AgentStep(
                planner_output=PlannerOutput(
                    observation="Error occurred",
                    reasoning=str(e),
                    next_action="",
                    is_completed=False,
                ),
                error=str(e),
                token_usage=total_token_usage,
            )
    
    async def step_streaming(
        self,
        context: NodeContext,
        screenshot_path: Optional[str] = None,
        log_dir: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """执行单步（流式）"""
        
        self.logger.logger.info(f"[Agent] 开始流式执行 - Node: {context.node_id}")
        
        total_token_usage: Dict[str, int] = {}
        planner_output: Optional[PlannerOutput] = None
        action: Optional[Action] = None
        actor_reasoning = ""
        
        try:
            # Step 1: Planner 流式规划
            yield {"type": "status", "content": "Start planning..."}
            
            async for event in self.planner.plan_streaming(
                task_description=context.task_description,
                objective=context.objective,
                guidance_steps=context.guidance_steps,
                history_md=context.history_md,
                screenshot_path=screenshot_path,
                log_dir=log_dir,
            ):
                yield event
                
                if event.get("type") == "plan_complete":
                    content = event.get("content", {})
                    planner_output = PlannerOutput(
                        observation=content.get("Observation", ""),
                        reasoning=content.get("Reasoning", ""),
                        next_action=content.get("Action") or "",
                        is_completed=content.get("MilestoneCompleted", False),
                    )
            
            if not planner_output:
                yield ErrorEvent(message="Planner 未返回有效结果").to_dict()
                return
            
            # 如果任务已完成
            if planner_output.is_completed:
                action = Action.stop()
                yield ActionEvent(action=action).to_dict()
                yield StepCompleteEvent(
                    step=AgentStep(
                        planner_output=planner_output,
                        action=action,
                        reasoning_text="Task completed",
                        token_usage=total_token_usage,
                    )
                ).to_dict()
                return
            
            # Step 2: Actor 执行
            yield {"type": "status", "content": "Start generating action..."}
            
            action, actor_reasoning, actor_tokens = await self.actor.act(
                instruction=planner_output.next_action,
                screenshot_path=screenshot_path,
                log_dir=log_dir,
            )
            
            for model, tokens in actor_tokens.items():
                total_token_usage[model] = total_token_usage.get(model, 0) + tokens
            
            yield ActionEvent(action=action).to_dict()
            yield StepCompleteEvent(
                step=AgentStep(
                    planner_output=planner_output,
                    action=action,
                    reasoning_text=actor_reasoning,
                    token_usage=total_token_usage,
                )
            ).to_dict()
            
        except Exception as e:
            self.logger.logger.error(f"[Agent] 流式执行失败: {e}")
            yield ErrorEvent(message=str(e)).to_dict()
```

---

## 5. Handler 开发

Handler 是与 FlowProcessor 交互的接口层。

**文件**: `handler_v2.py`

```python
"""
{NodeName} Handler V2 - 符合新架构的节点处理器
"""

from __future__ import annotations

import uuid
from typing import Dict, Any, List, AsyncGenerator, Optional

from useit_ai_run.node_handler.base_v2 import (
    BaseNodeHandlerV2,
    NodeContext as V2NodeContext,
    NodeCompleteEvent,
    ErrorEvent,
)
from useit_ai_run.utils.logger_utils import LoggerUtils

from .agent import MyAgent
from .models import NodeContext as AgentNodeContext, AgentStep


logger = LoggerUtils(component_name="MyNodeHandler")


class MyNodeHandler(BaseNodeHandlerV2):
    """
    节点处理器
    
    支持的节点类型：
    - my-node-type
    """
    
    @classmethod
    def supported_types(cls) -> List[str]:
        """返回支持的节点类型"""
        return ["my-node-type"]
    
    async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
        """执行节点"""
        
        logger.logger.info(f"[MyNodeHandler] 开始执行节点: {ctx.node_id}")
        
        # 生成唯一 ID
        cua_id = f"cua_{uuid.uuid4().hex[:8]}_{ctx.node_id}"
        
        try:
            # Step 1: 发送节点开始事件（首次调用）
            if self._is_first_call(ctx):
                yield {
                    "type": "node_start",
                    "nodeId": ctx.node_id,
                    "title": ctx.get_node_title(),
                    "nodeType": ctx.node_type,
                    "instruction": ctx.get_node_instruction(),
                }
            
            # Step 2: 发送 CUA 开始事件
            step_count = self._increment_step_count(ctx)
            yield {
                "type": "cua_start",
                "cuaId": cua_id,
                "step": step_count,
                "title": ctx.get_node_title(),
                "nodeId": ctx.node_id,
            }
            
            # Step 3: 创建 Agent
            agent = MyAgent(
                planner_model=ctx.planner_model,
                actor_model=ctx.actor_model,
                api_keys=ctx.planner_api_keys,
                node_id=ctx.node_id,
            )
            
            # Step 4: 转换上下文
            agent_context = self._convert_to_agent_context(ctx)
            
            # Step 5: 执行 Agent（流式）
            agent_step: Optional[AgentStep] = None
            planner_output_dict: Dict[str, Any] = {}
            
            async for event in agent.step_streaming(
                context=agent_context,
                screenshot_path=ctx.screenshot_path,
                log_dir=ctx.log_folder,
            ):
                event_type = event.get("type", "")
                
                # 转发推理事件
                if event_type == "reasoning_delta":
                    yield {
                        "type": "cua_delta",
                        "cuaId": cua_id,
                        "reasoning": event.get("content", ""),
                        "kind": event.get("source", "planner"),
                    }
                
                # 转发规划完成事件
                elif event_type == "plan_complete":
                    planner_output_dict = event.get("content", {})
                    yield {
                        "type": "planner_complete",
                        "content": {"vlm_plan": planner_output_dict},
                    }
                
                # 转发动作事件
                elif event_type == "action":
                    action = event.get("action", {})
                    yield {
                        "type": "cua_update",
                        "cuaId": cua_id,
                        "content": action,
                        "kind": "actor",
                    }
                    yield {
                        "type": "tool_call",
                        "action": action,
                    }
                
                # 捕获最终结果
                elif event_type == "step_complete":
                    agent_step = self._parse_step_complete(event.get("content", {}))
                
                # 转发状态事件
                elif event_type == "status":
                    yield {
                        "type": "status",
                        "content": event.get("content", ""),
                    }
                
                # 转发错误
                elif event_type == "error":
                    yield {
                        "type": "cua_end",
                        "cuaId": cua_id,
                        "status": "error",
                        "error": event.get("content", "Unknown error"),
                    }
                    yield ErrorEvent(
                        message=event.get("content", "Unknown error"),
                        node_id=ctx.node_id,
                    ).to_dict()
                    return
            
            # Step 6: 处理最终结果
            if agent_step:
                is_completed = agent_step.is_completed
                action_dict = agent_step.action.to_dict() if agent_step.action else {}
                
                # 生成动作标题
                action_title = self._generate_action_title(action_dict)
                
                # 发送 CUA 结束事件
                yield {
                    "type": "cua_end",
                    "cuaId": cua_id,
                    "status": "completed",
                    "title": action_title,
                    "action": action_dict,
                }
                
                # 构建 handler_result
                handler_result = agent_step.planner_output.to_dict() if agent_step.planner_output else {}
                handler_result["is_node_completed"] = is_completed
                handler_result["action"] = action_dict
                
                # 发送节点完成事件
                yield NodeCompleteEvent(
                    node_id=ctx.node_id,
                    node_type=ctx.node_type,
                    is_node_completed=is_completed,
                    handler_result=handler_result,
                    action_summary=action_title,
                ).to_dict()
            else:
                yield {
                    "type": "cua_end",
                    "cuaId": cua_id,
                    "status": "error",
                    "error": "Agent did not return a valid result",
                }
                yield ErrorEvent(
                    message="Agent did not return a valid result",
                    node_id=ctx.node_id,
                ).to_dict()
        
        except Exception as e:
            error_msg = f"节点执行失败: {str(e)}"
            logger.logger.error(error_msg, exc_info=True)
            
            yield {
                "type": "cua_end",
                "cuaId": cua_id,
                "status": "error",
                "error": error_msg,
            }
            yield ErrorEvent(message=error_msg, node_id=ctx.node_id).to_dict()
    
    # ==================== 辅助方法 ====================
    
    def _convert_to_agent_context(self, ctx: V2NodeContext) -> AgentNodeContext:
        """将 V2 NodeContext 转换为 Agent 的 NodeContext"""
        return AgentNodeContext(
            node_id=ctx.node_id,
            task_description=ctx.query,
            objective=ctx.get_node_instruction(),
            guidance_steps=self._get_guidance_steps(ctx.node_dict),
            history_md=ctx.get_history_md() if hasattr(ctx, 'get_history_md') else (ctx.history_md or ""),
            loop_context=ctx.get_loop_context(),
        )
    
    def _get_guidance_steps(self, node_dict: Dict[str, Any]) -> List[str]:
        """从节点配置中提取指导步骤"""
        if node_dict.get("milestone_steps"):
            return node_dict["milestone_steps"]
        
        trajectories = node_dict.get("trajectories", [])
        return [
            t.get("caption", {}).get("action", "")
            for t in trajectories
            if t.get("caption", {}).get("action")
        ]
    
    def _parse_step_complete(self, content: Dict[str, Any]) -> AgentStep:
        """解析 step_complete 事件内容"""
        from .models import PlannerOutput, Action, ActionType
        
        planner_dict = content.get("planner", {})
        planner_output = PlannerOutput(
            observation=planner_dict.get("Observation", ""),
            reasoning=planner_dict.get("Reasoning", ""),
            next_action=planner_dict.get("Action", ""),
            is_completed=planner_dict.get("MilestoneCompleted", False),
        )
        
        action_dict = content.get("action")
        action = None
        if action_dict:
            action_type_str = action_dict.get("type", "stop")
            try:
                action_type = ActionType(action_type_str)
            except ValueError:
                action_type = ActionType.STOP
            
            action = Action(
                action_type=action_type,
                param1=action_dict.get("param1"),
                param2=action_dict.get("param2"),
            )
        
        return AgentStep(
            planner_output=planner_output,
            action=action,
            reasoning_text=content.get("reasoning", ""),
            token_usage=content.get("token_usage", {}),
            error=content.get("error"),
        )
    
    def _generate_action_title(self, action: Optional[Dict[str, Any]]) -> str:
        """生成用户友好的动作标题"""
        if not action:
            return "Completed"
        
        action_type = action.get("type", "").lower()
        
        if action_type == "stop":
            return "Task Completed"
        else:
            return f"Action: {action_type}"
```

---

## 6. 注册与集成

### 6.1 导出公共接口

**文件**: `__init__.py`

```python
"""
{NodeName} 模块
"""

from .agent import MyAgent
from .handler_v2 import MyNodeHandler
from .models import (
    ActionType,
    Action,
    PlannerOutput,
    AgentStep,
    NodeContext,
)

__all__ = [
    "MyAgent",
    "MyNodeHandler",
    "ActionType",
    "Action",
    "PlannerOutput",
    "AgentStep",
    "NodeContext",
]
```

### 6.2 注册到 Registry

**文件**: `useit_ai_run/node_handler/registry.py`

在 `_register_defaults` 方法中添加：

```python
def _register_defaults(self):
    # ... 现有代码 ...
    
    # ===== 你的新节点 =====
    try:
        from .functional_nodes.{category}.{node_name}.handler_v2 import MyNodeHandler
        self.register(MyNodeHandler())
        logger.info("Registered MyNodeHandler")
    except ImportError as e:
        logger.warning(f"Failed to register MyNodeHandler: {e}")
```

### 6.3 定义节点类型常量（可选）

**文件**: `useit_ai_run/workflow_management/node_types.py`

```python
# 添加节点类型常量
MY_NODE_TYPE = "my-node-type"

# 添加到相应的集合
MY_NODE_TYPES = {
    MY_NODE_TYPE,
}
```

---

## 7. 事件流规范

Handler 必须按照以下顺序发送事件：

```
1. node_start (首次调用)
   ↓
2. tool_start
   ↓
3. tool_delta (多次，推理过程)
   ↓
4. planner_complete
   ↓
5. tool_call (动作)
   ↓
6. tool_end
   ↓
7. node_complete
```

### 事件格式详解

```python
# 1. 节点开始（首次调用时发送）
{
    "type": "node_start",
    "nodeId": str,
    "title": str,
    "nodeType": str,
    "instruction": str
}

# 2. CUA 开始
{
    "type": "tool_start",
    "cuaId": str,
    "step": int,
    "title": str,
    "nodeId": str
}

# 3. 推理增量（流式输出）
{
    "type": "tool_delta",
    "cuaId": str,
    "reasoning": str,
    "kind": "planner" | "actor"
}

# 4. 规划完成
{
    "type": "planner_complete",
    "content": {
        "vlm_plan": {...}
    }
}

# 5. 动作更新
{
    "type": "tool_call",
    "action": {...}
}

# 6. Tool Call 结束
{
    "type": "tool_end",
    "toolId": str,
    "status": "completed" | "error",
    "title": str,
    "action": {...}
}

# 7. 节点完成
{
    "type": "node_complete",
    "content": {
        "node_id": str,
        "node_type": str,
        "is_node_completed": bool,
        "vlm_plan": {...},
        "action_summary": str
    }
}

# 错误事件
{
    "type": "error",
    "content": str,
    "nodeId": str
}
```

---

## 8. 工具类复用

### 8.1 VLMClient

直接复用 `gui_v2` 的 VLMClient：

```python
from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.utils.llm_client import (
    VLMClient, LLMConfig
)

config = LLMConfig(
    model="gemini-3-flash-preview",
    max_tokens=4096,
    temperature=0.0,
    role="planner",  # 用于日志标识
    node_id="node_123",
)

vlm = VLMClient(config=config, api_keys={"GOOGLE_API_KEY": "..."})

# 非流式调用
response = await vlm.call(
    prompt="用户提示",
    system_prompt="系统提示",
    screenshot_path="/path/to/screenshot.png",
    log_dir="/path/to/logs",
)

# 流式调用
async for chunk in vlm.stream(...):
    if chunk["type"] == "delta":
        print(chunk["content"], end="")
    elif chunk["type"] == "complete":
        print(f"Total tokens: {chunk['token_usage']}")
```

### 8.2 图片处理工具

如果需要处理图片，可以复用：

```python
from useit_ai_run.node_handler.functional_nodes.computer_use.gui_v2.utils.image_utils import (
    resize_screenshot,
    get_image_size,
    draw_crosshair,
    draw_action_visualization,
)
```

### 8.3 日志工具

```python
from useit_ai_run.utils.logger_utils import LoggerUtils

logger = LoggerUtils(component_name="MyComponent")
logger.logger.info("Info message")
logger.logger.error("Error message", exc_info=True)
```

---

## 9. 测试指南

### 9.1 单元测试

```python
# tests/test_my_node_handler.py

import pytest
import asyncio

def test_import():
    """测试导入"""
    from useit_ai_run.node_handler.functional_nodes.{category}.{node_name} import (
        MyAgent,
        MyNodeHandler,
    )
    assert MyAgent is not None
    assert MyNodeHandler is not None

def test_supported_types():
    """测试支持的节点类型"""
    from useit_ai_run.node_handler.functional_nodes.{category}.{node_name} import MyNodeHandler
    
    handler = MyNodeHandler()
    types = handler.supported_types()
    
    assert "my-node-type" in types

@pytest.mark.asyncio
async def test_agent_step():
    """测试 Agent 执行"""
    from useit_ai_run.node_handler.functional_nodes.{category}.{node_name} import (
        MyAgent,
        NodeContext,
    )
    
    agent = MyAgent(
        planner_model="gemini-3-flash-preview",
        actor_model="gemini-3-flash-preview",
        api_keys={"GOOGLE_API_KEY": "your-key"},
    )
    
    context = NodeContext(
        node_id="test_node",
        task_description="Test task",
        objective="Test objective",
    )
    
    result = await agent.step(context)
    
    assert result is not None
    assert result.planner_output is not None
```

### 9.2 集成测试

```bash
# 启动服务器
python app.py

# 运行测试
python test_airun.py --graph_dir test_workflow --screenshots_dir test_screenshots --port 5000
```

---

## 10. 完整示例

参考 `gui_v2` 模块的完整实现：

```
useit_ai_run/node_handler/functional_nodes/computer_use/gui_v2/
├── __init__.py          # 导出公共接口
├── models.py            # 数据模型（ActionType, DeviceAction, PlannerOutput, AgentStep, NodeContext）
├── agent.py             # GUIAgent（协调 Planner 和 Actor）
├── handler_v2.py        # 新版 Handler（实现 BaseNodeHandlerV2）
├── core/
│   ├── __init__.py
│   ├── planner.py       # Planner（观察截图，决定下一步）
│   ├── actor.py         # Actor（生成具体的 GUI 动作）
│   └── intent_refiner.py # IntentRefiner + CompletionSummarizer
├── utils/
│   ├── __init__.py
│   ├── llm_client.py    # VLMClient（统一的 LLM 调用封装）
│   └── image_utils.py   # 图片处理工具
└── prompts/
    └── __init__.py
```

---

## 11. Checklist

开发新节点时，确保完成以下步骤：

### 基础结构
- [ ] 创建目录结构
- [ ] 定义数据模型 (`models.py`)
- [ ] 实现 Planner (`core/planner.py`)
- [ ] 实现 Actor (`core/actor.py`)
- [ ] 实现 Agent (`agent.py`)
- [ ] 实现 Handler (`handler_v2.py`)
- [ ] 导出公共接口 (`__init__.py`)

### 注册与集成
- [ ] 在 `registry.py` 中注册 Handler
- [ ] （可选）在 `node_types.py` 中定义节点类型常量

### 事件流
- [ ] 发送 `node_start` 事件（首次调用）
- [ ] 发送 `cua_start` 事件
- [ ] 发送 `cua_delta` 事件（推理过程）
- [ ] 发送 `planner_complete` 事件
- [ ] 发送 `cua_update` / `tool_call` 事件
- [ ] 发送 `cua_end` 事件
- [ ] 发送 `node_complete` 事件
- [ ] 正确处理错误并发送 `error` 事件

### 测试
- [ ] 编写单元测试
- [ ] 运行集成测试
- [ ] 验证事件流格式

### 文档
- [ ] 更新 README（如果需要）
- [ ] 添加代码注释

---

## 相关文档

| 文档 | 说明 |
|------|------|
| `node_handler/HOW_TO_ADD_NEW_NODE.md` | 简单节点添加指南 |
| `node_handler/base_v2.py` | BaseNodeHandlerV2 接口定义 |
| `node_handler/registry.py` | Handler 注册表 |
| `gui_v2/` | 完整参考实现 |

---

## 总结

开发一个带有 Planner-Actor 架构的 Node Handler 需要：

1. **定义数据模型** - 动作类型、输出格式、事件类型
2. **实现 Planner** - 高层次规划，决定"做什么"
3. **实现 Actor** - 低层次执行，决定"怎么做"
4. **实现 Agent** - 协调 Planner 和 Actor
5. **实现 Handler** - 与 FlowProcessor 交互，转换事件流
6. **注册到 Registry** - 使节点可被系统发现

遵循事件流规范，复用现有工具类，即可完成一个符合架构的智能节点处理器。
