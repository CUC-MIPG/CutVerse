# AI_Run 迁移到 CUAAgent 输出格式方案

## 📋 总体目标

将 AI_Run 的 TeachmodeActor 输出格式完全替换为 CUAAgent 兼容格式，使 AI_Run 可以直接替换 engineering_agent 中的 CUAAgent。

## 🔍 当前架构分析

### 1. 当前 TeachmodeActor 调用方式

**位置**: `useit_ai_run/loop/node_inference/computer_use.py:168-174`

```python
# 当前调用
action, action_summary_from_actor, is_task_completed, actor_token_usage = teachmode_actor(
    model=actor_model,
    instruction=simple_planner_instruction,
    formatted_gui=formatted_gui_str,
    screenshot_path=screenshot_path,
    logging_dir=log_folder,
)
```

**返回值格式**:
```python
# action 格式
{
    "action": "CLICK",  # or "TYPE", "SCROLL", "MOVE", "WAIT", "STOP", "ERROR"
    "value": "button text or input text",
    "position": [x, y]
}

# 完整返回
(action_dict, action_summary_str, complete_flag, token_usage_dict)
```

### 2. CUAAgent 输出格式 (目标)

**位置**: `engineering_agent/backend/app/services/agent/cua_agent.py`

**流式输出事件**:
```python
async for event in cua_agent.a_run(input_text, messages, images=[...]):
    # Event 格式
    {"type": "reasoning_delta", "content": "I can see..."}
    {"type": "reasoning_summary", "content": "Full reasoning..."}
    {"type": "tool_call", "action": {
        "action_type": "click",  # OpenAI 格式
        "button": "left",
        "x": 100,
        "y": 200
    }}
    {"type": "final", "output": {
        "summaries": ["reasoning text"],
        "tool_calls": [{"action_type": "click", ...}]
    }}
    {"type": "status", "content": "Done"}
    {"type": "error", "content": "error message"}
```

## 🎯 修改方案

### 阶段 1: 清理旧文件

删除之前创建的 ModernActor 系列文件：

```bash
删除文件列表:
- useit_ai_run/gui_agent/actor/modern_actor.py
- useit_ai_run/gui_agent/actor/modern_actor_with_tracking.py
- useit_ai_run/gui_agent/actor/streaming_modern_actor.py
- MODERN_ACTOR_INTEGRATION.md
- TRACKING_AND_STREAMING_GUIDE.md
- SOLUTION_SUMMARY.md
- test_tracking_and_streaming.py
- test_modern_actor.py
```

### 阶段 2: Action 格式转换映射

创建格式转换模块：`useit_ai_run/gui_agent/actor/action_format_converter.py`

```python
"""
Action 格式转换器
将 AI_Run 内部格式与 CUAAgent (OpenAI) 格式互相转换
"""

def airun_to_cua_format(action_dict: dict) -> dict:
    """
    AI_Run 格式 -> CUAAgent (OpenAI) 格式

    Input (AI_Run):
        {"action": "CLICK", "value": "Submit", "position": [100, 200]}

    Output (CUA):
        {"action_type": "click", "button": "left", "x": 100, "y": 200}
    """
    action_type = action_dict.get("action", "").lower()
    value = action_dict.get("value", "")
    position = action_dict.get("position", [0, 0])

    # 映射表
    type_mapping = {
        "click": "click",
        "type": "type",
        "scroll": "scroll",
        "move": "move",
        "wait": "wait",
        "stop": "stop",
        "error": "error"
    }

    cua_action = {
        "action_type": type_mapping.get(action_type, action_type)
    }

    # 根据类型添加特定字段
    if action_type == "click":
        cua_action.update({
            "button": "left",
            "x": int(position[0]) if position else 0,
            "y": int(position[1]) if position else 0
        })
    elif action_type == "type":
        cua_action.update({
            "text": value,
            "x": int(position[0]) if position else 0,
            "y": int(position[1]) if position else 0
        })
    elif action_type == "scroll":
        # value 可能是 "up", "down" 或滚动数组
        scroll_data = action_dict.get("scroll", [0, 0])
        cua_action.update({
            "scroll_x": scroll_data[0] if len(scroll_data) > 0 else 0,
            "scroll_y": scroll_data[1] if len(scroll_data) > 1 else 0,
            "x": int(position[0]) if position else 0,
            "y": int(position[1]) if position else 0
        })
    elif action_type == "move":
        cua_action.update({
            "x": int(position[0]) if position else 0,
            "y": int(position[1]) if position else 0
        })

    return cua_action


def cua_to_airun_format(cua_action: dict) -> dict:
    """
    CUAAgent (OpenAI) 格式 -> AI_Run 格式

    Input (CUA):
        {"action_type": "click", "button": "left", "x": 100, "y": 200}

    Output (AI_Run):
        {"action": "CLICK", "value": "", "position": [100, 200]}
    """
    action_type = cua_action.get("action_type", "").upper()

    airun_action = {
        "action": action_type,
        "value": "",
        "position": [0, 0]
    }

    # 提取坐标
    x = cua_action.get("x", 0)
    y = cua_action.get("y", 0)
    airun_action["position"] = [x, y]

    # 根据类型提取 value
    if action_type == "TYPE":
        airun_action["value"] = cua_action.get("text", "")
    elif action_type == "SCROLL":
        # 转换滚动方向
        scroll_y = cua_action.get("scroll_y", 0)
        if scroll_y > 0:
            airun_action["value"] = "down"
        elif scroll_y < 0:
            airun_action["value"] = "up"
        airun_action["scroll"] = [
            cua_action.get("scroll_x", 0),
            scroll_y
        ]

    return airun_action
```

### 阶段 3: 修改 TeachmodeActor

**位置**: `useit_ai_run/gui_agent/actor/teachmode_actor.py`

**修改方向**:

```python
class TeachmodeActor:
    """
    TeachmodeActor - 支持 CUAAgent 兼容格式

    新增模式:
    - output_format: "cua" (CUAAgent 格式) or "airun" (传统格式)
    """

    def __init__(self,
                 llm_model="gpt-4.1-2025-04-14",
                 os_name="Windows",
                 api_keys=None,
                 local_cua_model_url="http://89.169.96.139:8000/",
                 output_format="cua"):  # 新增参数

        self.output_format = output_format
        # ... 其他初始化

    def __call__(self,
                 model: str = "oai-operator",
                 instruction: dict = {},
                 formatted_gui="",
                 screenshot_path="",
                 logging_dir=".cache/"):
        '''
        Returns:
            如果 output_format == "cua":
                返回 CUAAgent 兼容格式
            如果 output_format == "airun":
                返回传统格式 (向后兼容)
        '''

        # 执行 agent
        response, complete_flag, token_usage = self._execute_agent(...)

        # 格式转换
        if self.output_format == "cua":
            # 转换为 CUAAgent 格式
            from .action_format_converter import airun_to_cua_format
            cua_action = airun_to_cua_format(response)

            # 返回 CUAAgent 兼容的字典格式
            return {
                "action": cua_action,
                "action_summary": action_summary_str,
                "complete_flag": complete_flag,
                "token_usage": token_usage,
                "reasoning": ""  # 如果有思考过程可以添加
            }
        else:
            # 传统格式 (向后兼容)
            action_summary_str = self._format_action_summary_string(response)
            return response, action_summary_str, complete_flag, token_usage
```

### 阶段 4: 修改调用代码

**位置**: `useit_ai_run/loop/node_inference/computer_use.py:168-174`

**修改前**:
```python
action, action_summary_from_actor, is_task_completed, actor_token_usage = teachmode_actor(
    model=actor_model,
    instruction=simple_planner_instruction,
    formatted_gui=formatted_gui_str,
    screenshot_path=screenshot_path,
    logging_dir=log_folder,
)
```

**修改后**:
```python
# 选项 1: 使用 CUA 格式 (字典返回)
result = teachmode_actor(
    model=actor_model,
    instruction=simple_planner_instruction,
    formatted_gui=formatted_gui_str,
    screenshot_path=screenshot_path,
    logging_dir=log_folder,
)

# 提取字段
action = result["action"]  # CUA 格式 {"action_type": "click", ...}
action_summary_from_actor = result["action_summary"]
is_task_completed = result["complete_flag"]
actor_token_usage = result["token_usage"]
```

### 阶段 5: 支持流式输出 (可选，未来升级)

为了完全与 CUAAgent 兼容，可以添加异步流式支持：

```python
class TeachmodeActor:
    async def a_run(self,
                    input_text: str,
                    messages: Optional[List[Dict]] = None,
                    images: Optional[List[str]] = None,
                    session_id: Optional[str] = None,
                    **kwargs):
        """
        异步流式运行 (完全兼容 CUAAgent.a_run)

        Yields:
            {"type": "reasoning_delta", "content": "..."}
            {"type": "tool_call", "action": {...}}
            {"type": "final", "output": {...}}
        """
        # 调用底层 agent
        # 流式返回事件
        yield {"type": "reasoning_delta", "content": "Processing..."}

        # 执行 action
        action_dict = self._execute_sync(...)

        # 转换为 CUA 格式
        cua_action = airun_to_cua_format(action_dict)

        yield {"type": "tool_call", "action": cua_action}

        yield {"type": "final", "output": {
            "summaries": ["reasoning"],
            "tool_calls": [cua_action]
        }}

        yield {"type": "status", "content": "Done"}
```

## 📊 输出格式对比表

| 字段 | AI_Run (旧) | CUAAgent (新) | 说明 |
|------|------------|---------------|------|
| **Action Type** | `"CLICK"` | `"click"` | 小写 |
| **坐标** | `"position": [x, y]` | `"x": x, "y": y` | 分离字段 |
| **按钮** | 无 | `"button": "left"` | 明确按钮 |
| **文本** | `"value": "text"` | `"text": "text"` | 字段名不同 |
| **滚动** | `"scroll": [x, y]` | `"scroll_x": x, "scroll_y": y` | 分离字段 |

## 🔄 迁移步骤

### Step 1: 准备阶段
```bash
# 1. 删除旧的 ModernActor 文件
rm useit_ai_run/gui_agent/actor/modern_actor*.py
rm MODERN_ACTOR_INTEGRATION.md
rm test_modern_actor.py
# ... 其他清理
```

### Step 2: 创建转换模块
```bash
# 创建 action_format_converter.py
touch useit_ai_run/gui_agent/actor/action_format_converter.py
```

### Step 3: 修改 TeachmodeActor
```bash
# 修改 teachmode_actor.py
# - 添加 output_format 参数
# - 添加格式转换逻辑
# - 返回字典而不是元组
```

### Step 4: 更新调用代码
```bash
# 修改 computer_use.py
# - 修改 teachmode_actor 调用方式
# - 适配新的返回格式
```

### Step 5: 测试验证
```bash
# 运行测试确保兼容性
python test_streaming_api.py --mode stream
```

## ✅ 验证清单

- [ ] 删除所有 ModernActor 相关文件
- [ ] 创建 action_format_converter.py
- [ ] 修改 TeachmodeActor 添加 output_format 参数
- [ ] 修改 computer_use.py 调用代码
- [ ] 修改 useit_loop.py 适配新格式
- [ ] 更新 app.py / app_async.py 返回格式
- [ ] 运行测试验证功能
- [ ] 更新文档

## 🎯 最终目标

完成后，AI_Run 的 TeachmodeActor 将：
1. ✅ 输出格式与 CUAAgent 完全一致
2. ✅ 可以直接替换 engineering_agent 中的 CUAAgent
3. ✅ 支持向后兼容 (通过 output_format 参数)
4. ✅ 未来可扩展为完全异步流式 (a_run 方法)

这样，AI_Run 就成为了一个独立的、兼容 CUAAgent 格式的完整 Planner + Actor 服务！
