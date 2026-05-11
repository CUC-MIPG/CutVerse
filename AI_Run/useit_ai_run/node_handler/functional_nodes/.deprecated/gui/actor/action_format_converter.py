"""
Action 格式转换器
将 AI_Run 内部格式与 CUAAgent (OpenAI) 格式互相转换
"""
from typing import Dict, Any, Optional


def airun_to_cua_format(action_dict: Dict[str, Any]) -> Dict[str, Any]:
    """
    AI_Run 格式 -> CUAAgent (OpenAI) 格式

    Args:
        action_dict: AI_Run 格式的 action
            {"action": "CLICK", "value": "Submit", "position": [100, 200]}

    Returns:
        CUAAgent 格式的 action
            {"action_type": "click", "button": "left", "x": 100, "y": 200}

    Examples:
        >>> airun_to_cua_format({"action": "CLICK", "value": "", "position": [100, 200]})
        {'action_type': 'click', 'button': 'left', 'x': 100, 'y': 200}

        >>> airun_to_cua_format({"action": "TYPE", "value": "hello", "position": [100, 200]})
        {'action_type': 'type', 'text': 'hello', 'x': 100, 'y': 200}
    """
    action_type = action_dict.get("action", "").lower()
    value = action_dict.get("value", "")
    position = action_dict.get("position", [0, 0])

    # 映射表：AI_Run -> CUA
    type_mapping = {
        "click": "click",
        "type": "type",
        "scroll": "scroll",
        "move": "move",
        "wait": "wait",
        "stop": "stop",
        "error": "error",
        "finish_milestone": "finish_milestone"  # 特殊类型
    }

    # 基础 action
    cua_action: Dict[str, Any] = {
        "action_type": type_mapping.get(action_type, action_type)
    }

    # 根据类型添加特定字段
    if action_type == "click":
        cua_action.update({
            "button": "left",
            "x": int(position[0]) if position and len(position) > 0 else 0,
            "y": int(position[1]) if position and len(position) > 1 else 0
        })

    elif action_type == "type":
        cua_action.update({
            "text": value,
            "x": int(position[0]) if position and len(position) > 0 else 0,
            "y": int(position[1]) if position and len(position) > 1 else 0
        })

    elif action_type == "scroll":
        # value 可能是 "up", "down" 或滚动数组
        scroll_data = action_dict.get("scroll", [0, 0])

        # 如果没有 scroll 字段，从 value 推断
        if not scroll_data or scroll_data == [0, 0]:
            if value == "up":
                scroll_data = [0, -100]
            elif value == "down":
                scroll_data = [0, 100]
            elif value == "left":
                scroll_data = [-100, 0]
            elif value == "right":
                scroll_data = [100, 0]

        cua_action.update({
            "scroll_x": scroll_data[0] if isinstance(scroll_data, list) and len(scroll_data) > 0 else 0,
            "scroll_y": scroll_data[1] if isinstance(scroll_data, list) and len(scroll_data) > 1 else 0,
            "x": int(position[0]) if position and len(position) > 0 else 0,
            "y": int(position[1]) if position and len(position) > 1 else 0
        })

    elif action_type == "move":
        cua_action.update({
            "x": int(position[0]) if position and len(position) > 0 else 0,
            "y": int(position[1]) if position and len(position) > 1 else 0
        })

    elif action_type == "wait":
        # value 可能包含等待时间
        wait_time = 5  # 默认 5 秒
        if value:
            try:
                # 尝试从 value 中提取数字
                import re
                match = re.search(r'\d+', str(value))
                if match:
                    wait_time = int(match.group())
            except:
                pass
        cua_action["seconds"] = wait_time

    elif action_type == "error":
        cua_action["message"] = value

    elif action_type == "finish_milestone":
        # 保留原始消息
        cua_action["message"] = action_dict.get("message", "Milestone completed")

    return cua_action


def cua_to_airun_format(cua_action: Dict[str, Any]) -> Dict[str, Any]:
    """
    CUAAgent (OpenAI) 格式 -> AI_Run 格式

    Args:
        cua_action: CUAAgent 格式的 action
            {"action_type": "click", "button": "left", "x": 100, "y": 200}

    Returns:
        AI_Run 格式的 action
            {"action": "CLICK", "value": "", "position": [100, 200]}

    Examples:
        >>> cua_to_airun_format({"action_type": "click", "button": "left", "x": 100, "y": 200})
        {'action': 'CLICK', 'value': '', 'position': [100, 200]}

        >>> cua_to_airun_format({"action_type": "type", "text": "hello", "x": 100, "y": 200})
        {'action': 'TYPE', 'value': 'hello', 'position': [100, 200]}
    """
    action_type = cua_action.get("action_type", "").upper()

    airun_action: Dict[str, Any] = {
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
        scroll_x = cua_action.get("scroll_x", 0)
        scroll_y = cua_action.get("scroll_y", 0)

        # 设置 value 为方向字符串
        if scroll_y > 0:
            airun_action["value"] = "down"
        elif scroll_y < 0:
            airun_action["value"] = "up"
        elif scroll_x > 0:
            airun_action["value"] = "right"
        elif scroll_x < 0:
            airun_action["value"] = "left"

        # 保留原始滚动数据
        airun_action["scroll"] = [scroll_x, scroll_y]

    elif action_type == "WAIT":
        seconds = cua_action.get("seconds", 5)
        airun_action["value"] = f"{seconds} seconds"

    elif action_type == "ERROR":
        airun_action["value"] = cua_action.get("message", "Unknown error")

    elif action_type == "FINISH_MILESTONE":
        airun_action["value"] = cua_action.get("message", "Milestone completed")

    return airun_action


def format_action_summary(cua_action: Dict[str, Any]) -> str:
    """
    根据 CUA 格式的 action 生成人类可读的摘要

    Args:
        cua_action: CUA 格式的 action

    Returns:
        人类可读的 action 摘要字符串

    Examples:
        >>> format_action_summary({"action_type": "click", "x": 100, "y": 200})
        'Clicked at [100, 200].'

        >>> format_action_summary({"action_type": "type", "text": "hello", "x": 100, "y": 200})
        'Typed 'hello' at [100, 200].'
    """
    action_type = cua_action.get("action_type", "unknown")
    x = cua_action.get("x", 0)
    y = cua_action.get("y", 0)

    pos_str = f"at [{int(x)}, {int(y)}]" if (x != 0 or y != 0) else ""

    if action_type == "click":
        button = cua_action.get("button", "left")
        summary = f"Clicked ({button} button)"
        if pos_str:
            summary += f" {pos_str}"

    elif action_type == "type":
        text = cua_action.get("text", "")
        summary = f"Typed '{text}'"
        if pos_str:
            summary += f" {pos_str}"

    elif action_type == "scroll":
        scroll_x = cua_action.get("scroll_x", 0)
        scroll_y = cua_action.get("scroll_y", 0)

        direction = ""
        if scroll_y > 0:
            direction = "down"
        elif scroll_y < 0:
            direction = "up"
        elif scroll_x > 0:
            direction = "right"
        elif scroll_x < 0:
            direction = "left"

        summary = f"Scrolled {direction}" if direction else "Scrolled"
        if pos_str:
            summary += f" {pos_str}"

    elif action_type == "move":
        summary = f"Moved mouse {pos_str}" if pos_str else "Moved mouse"

    elif action_type == "wait":
        seconds = cua_action.get("seconds", 5)
        summary = f"Waited for {seconds} seconds"

    elif action_type == "stop":
        summary = "Process stopped"

    elif action_type == "error":
        message = cua_action.get("message", "Unknown error")
        summary = f"Encountered an error: {message}"

    elif action_type == "finish_milestone":
        message = cua_action.get("message", "Milestone completed")
        summary = message

    else:
        summary = f"Performed action '{action_type}'"
        if pos_str:
            summary += f" {pos_str}"

    return summary.strip() + "."


# 测试代码
if __name__ == "__main__":
    import doctest
    doctest.testmod()

    # 测试示例
    print("=" * 60)
    print("Testing action_format_converter")
    print("=" * 60)

    # 测试 CLICK
    airun_click = {"action": "CLICK", "value": "Submit", "position": [100, 200]}
    cua_click = airun_to_cua_format(airun_click)
    print(f"\nAI_Run CLICK: {airun_click}")
    print(f"CUA CLICK: {cua_click}")
    print(f"Summary: {format_action_summary(cua_click)}")

    # 测试 TYPE
    airun_type = {"action": "TYPE", "value": "hello world", "position": [150, 250]}
    cua_type = airun_to_cua_format(airun_type)
    print(f"\nAI_Run TYPE: {airun_type}")
    print(f"CUA TYPE: {cua_type}")
    print(f"Summary: {format_action_summary(cua_type)}")

    # 测试 SCROLL
    airun_scroll = {"action": "SCROLL", "value": "down", "position": [200, 300], "scroll": [0, 100]}
    cua_scroll = airun_to_cua_format(airun_scroll)
    print(f"\nAI_Run SCROLL: {airun_scroll}")
    print(f"CUA SCROLL: {cua_scroll}")
    print(f"Summary: {format_action_summary(cua_scroll)}")

    # 测试逆向转换
    print("\n" + "=" * 60)
    print("Testing reverse conversion")
    print("=" * 60)

    cua_back = cua_to_airun_format(cua_click)
    print(f"\nCUA -> AI_Run CLICK: {cua_back}")

    cua_back_type = cua_to_airun_format(cua_type)
    print(f"CUA -> AI_Run TYPE: {cua_back_type}")
