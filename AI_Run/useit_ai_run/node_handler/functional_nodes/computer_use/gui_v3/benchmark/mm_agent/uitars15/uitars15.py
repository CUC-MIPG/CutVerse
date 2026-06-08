"""
UITars 1.5 Agent — Benchmark Edition (Cleaned Up)

保留内容（benchmark 路径实际用到的）：
- parse_action_to_structure_output：结构化解析，uitars15_planner.py 直接 import 使用
- UITarsAgent：封装 vLLM / Doubao 推理 + 多轮历史管理

移除内容（原版遗留的 pyautogui / mobile 代码）：
- parsing_response_to_pyautogui_code：生成 pyautogui 脚本，benchmark 不用
- add_box_token：pyautogui 预处理辅助，已无用
- MOBILE_USE_DOUBAO / GROUNDING_DOUBAO：手机/grounding prompt，Desktop benchmark 不用
- platform 属性：仅在 pyautogui scroll 代码中用来区分 Ubuntu/Windows scroll 量
"""

import os
import re
import base64
import logging
import ast
import math
from typing import Optional, Dict, List, Tuple, Union

from loguru import logger

# ── 终止词 ────────────────────────────────────────────────────────────────────

FINISH_WORD = "finished"
WAIT_WORD = "wait"
ENV_FAIL_WORD = "error_env"

# ── 图像 resize 常量 ───────────────────────────────────────────────────────────

IMAGE_FACTOR = 28
MIN_PIXELS = 100 * 28 * 28
MAX_PIXELS = 16384 * 28 * 28
MAX_RATIO = 200


# ── 坐标 / 解析辅助函数 ────────────────────────────────────────────────────────

def convert_point_to_coordinates(text: str) -> str:
    """把 <point>x y</point> 替换成 (x,y) 字符串，坐标值不变（0-1000 空间）。"""
    pattern = r"<point>(\d+)\s+(\d+)</point>"
    def replace_match(match):
        x, y = map(int, match.groups())
        return f"({x},{y})"
    text = re.sub(r"\[EOS\]", "", text)
    return re.sub(pattern, replace_match, text).strip()


def parse_action(action_str: str) -> Optional[Dict]:
    """把一条 pyautogui-style action 字符串解析为 {function, args} dict。"""
    try:
        node = ast.parse(action_str, mode='eval')
        if not isinstance(node, ast.Expression):
            return None
        call = node.body
        if not isinstance(call, ast.Call):
            return None
        if isinstance(call.func, ast.Name):
            func_name = call.func.id
        elif isinstance(call.func, ast.Attribute):
            func_name = call.func.attr
        else:
            return None
        kwargs = {}
        for kw in call.keywords:
            key = kw.arg
            if isinstance(kw.value, ast.Constant):
                value = kw.value.value
            elif isinstance(kw.value, ast.Str):
                value = kw.value.s
            else:
                value = None
            kwargs[key] = value
        return {'function': func_name, 'args': kwargs}
    except Exception:
        return None


def escape_single_quotes(text: str) -> str:
    """转义未转义的单引号（用于 type 指令中的内容）。"""
    return re.sub(r"(?<!\\)'", r"\\'", text)


def round_by_factor(number: int, factor: int) -> int:
    return round(number / factor) * factor


def ceil_by_factor(number: int, factor: int) -> int:
    return math.ceil(number / factor) * factor


def floor_by_factor(number: int, factor: int) -> int:
    return math.floor(number / factor) * factor


def smart_resize(
    height: int, width: int,
    factor: int = IMAGE_FACTOR,
    min_pixels: int = MIN_PIXELS,
    max_pixels: int = MAX_PIXELS,
) -> tuple:
    if max(height, width) / min(height, width) > MAX_RATIO:
        raise ValueError(f"aspect ratio > {MAX_RATIO}")
    h_bar = max(factor, round_by_factor(height, factor))
    w_bar = max(factor, round_by_factor(width, factor))
    if h_bar * w_bar > max_pixels:
        beta = math.sqrt((height * width) / max_pixels)
        h_bar = floor_by_factor(height / beta, factor)
        w_bar = floor_by_factor(width / beta, factor)
    elif h_bar * w_bar < min_pixels:
        beta = math.sqrt(min_pixels / (height * width))
        h_bar = ceil_by_factor(height * beta, factor)
        w_bar = ceil_by_factor(width * beta, factor)
    return h_bar, w_bar


def parse_action_to_structure_output(
    text: str,
    factor: int,
    origin_resized_height: int,
    origin_resized_width: int,
    model_type: str = "qwen25vl",
    max_pixels: int = 16384 * 28 * 28,
    min_pixels: int = 100 * 28 * 28,
) -> List[Dict]:
    """
    把模型原始输出解析为结构化 action 列表。

    每个 action dict 含:
        action_type   : str  (click / type / scroll / hotkey / …)
        action_inputs : dict (start_box / end_box / content / key / direction)
        thought       : str
        reflection    : str | None
        text          : str  (原始完整文本)

    坐标在 action_inputs 里以 0-1 相对值存储
    （uitars/qwen2vl 除以 factor；qwen25vl 除以 smart_resize 尺寸）。
    """
    text = text.strip()

    if "<point>" in text:
        text = convert_point_to_coordinates(text)
    if "start_point=" in text:
        text = text.replace("start_point=", "start_box=")
    if "end_point=" in text:
        text = text.replace("end_point=", "end_box=")
    if "point=" in text:
        text = text.replace("point=", "start_box=")

    if model_type == "qwen25vl":
        smart_resize_height, smart_resize_width = smart_resize(
            origin_resized_height, origin_resized_width,
            factor=IMAGE_FACTOR, min_pixels=min_pixels, max_pixels=max_pixels,
        )

    # 提取 Thought / Reflection
    if text.startswith("Thought:"):
        thought_pattern = r"Thought: (.+?)(?=\s*Action: |$)"
        thought_hint = "Thought: "
    elif text.startswith("Reflection:"):
        thought_pattern = r"Reflection: (.+?)Action_Summary: (.+?)(?=\s*Action: |$)"
        thought_hint = "Reflection: "
    elif text.startswith("Action_Summary:"):
        thought_pattern = r"Action_Summary: (.+?)(?=\s*Action: |$)"
        thought_hint = "Action_Summary: "
    else:
        thought_pattern = r"Thought: (.+?)(?=\s*Action: |$)"
        thought_hint = "Thought: "

    reflection, thought = None, None
    thought_match = re.search(thought_pattern, text, re.DOTALL)
    if thought_match:
        if len(thought_match.groups()) == 1:
            thought = thought_match.group(1).strip()
        elif len(thought_match.groups()) == 2:
            thought = thought_match.group(2).strip()
            reflection = thought_match.group(1).strip()

    assert "Action:" in text
    action_str = text.split("Action: ")[-1]

    tmp_all_action = action_str.split("')\n\n")
    all_action = []
    for action_str in tmp_all_action:
        if "type(content" in action_str:
            def escape_quotes(match):
                return match.group(1)
            pattern = r"type\(content='(.*?)'\)"
            content = re.sub(pattern, escape_quotes, action_str)
            action_str = escape_single_quotes(content)
            action_str = "type(content='" + action_str + "')"
        all_action.append(action_str)

    parsed_actions = [parse_action(a.replace("\n", "\\n").lstrip()) for a in all_action]
    actions = []
    for action_instance, raw_str in zip(parsed_actions, all_action):
        if action_instance is None:
            raise ValueError(f"Action can't parse: {raw_str}")
        action_type = action_instance["function"]
        params = action_instance["args"]

        action_inputs = {}
        for param_name, param in params.items():
            if param == "":
                continue
            param = param.lstrip()
            action_inputs[param_name.strip()] = param

            if "start_box" in param_name or "end_box" in param_name:
                ori_box = param
                numbers = ori_box.replace("(", "").replace(")", "").split(",")
                if model_type == "qwen25vl":
                    float_numbers = []
                    for num_idx, num in enumerate(numbers):
                        num = float(num)
                        if (num_idx + 1) % 2 == 0:
                            float_numbers.append(float(num / smart_resize_height))
                        else:
                            float_numbers.append(float(num / smart_resize_width))
                else:
                    float_numbers = [float(num) / factor for num in numbers]

                if len(float_numbers) == 2:
                    float_numbers = [float_numbers[0], float_numbers[1],
                                     float_numbers[0], float_numbers[1]]
                action_inputs[param_name.strip()] = str(float_numbers)

        actions.append({
            "reflection": reflection,
            "thought": thought,
            "action_type": action_type,
            "action_inputs": action_inputs,
            "text": text,
        })
    return actions


# ── Prompt 模板 ────────────────────────────────────────────────────────────────

COMPUTER_USE_DOUBAO = """You are a GUI agent. You are given a task and your action history, with screenshots. You need to perform the next action to complete the task.

## Output Format
You should first think about the reasoning process in the mind and then provide the user with the answer.
The reasoning process is enclosed within <think> </think> tags
After the <think> tags, you should place final answer, which concludes your summarized thought and your action.

For example,
```
<think>detailed reasoning content here</think>
Thought: a small plan and finally summarize your next action (with its target element) in one sentence
Action: ...
```

## Action Space

click(point='<point>x1 y1</point>')
left_double(point='<point>x1 y1</point>')
right_single(point='<point>x1 y1</point>')
drag(start_point='<point>x1 y1</point>', end_point='<point>x2 y2</point>')
hotkey(key='ctrl c') # Split keys with a space and use lowercase. Also, do not use more than 3 keys in one hotkey action.
type(content='xxx') # Use escape characters \\', \\\", and \\n in content part to ensure we can parse the content in normal python string format. If you want to submit your input, use \\n at the end of content.
scroll(point='<point>x1 y1</point>', direction='down or up or right or left') # Show more information on the `direction` side.
wait() #Sleep for 5s and take a screenshot to check for any changes.
finished(content='xxx') # Use escape characters \\', \\", and \\n in content part to ensure we can parse the content in normal python string format.

## Output Example
<think>Now that...</think>
Thought: Let's click ...
Action: click(point='<point>100 200</point>')

## Note
- Use {language} in `Thought` part.
- Write a small plan and finally summarize your next action (with its target element) in one sentence in `Thought` part.
- If you have executed several same actions (like repeatedly clicking the same point) but the screen keeps no change, please try to execute a modified action when necessary.

## User Instruction
{instruction}
"""

COMPUTER_USE_NO_THINKING = """You are a GUI agent. You are given a task and your action history, with screenshots. You need to perform the next action to complete the task.

## Output Format
```
Thought: ...
Action: ...
```

## Action Space

click(point='<point>x1 y1</point>')
left_double(point='<point>x1 y1</point>')
right_single(point='<point>x1 y1</point>')
drag(start_point='<point>x1 y1</point>', end_point='<point>x2 y2</point>')
hotkey(key='ctrl c') # Split keys with a space and use lowercase. Also, do not use more than 3 keys in one hotkey action.
type(content='xxx') # Use escape characters \\', \\\", and \\n in content part to ensure we can parse the content in normal python string format. If you want to submit your input, use \\n at the end of content.
scroll(point='<point>x1 y1</point>', direction='down or up or right or left') # Show more information on the `direction` side.
wait() #Sleep for 5s and take a screenshot to check for any changes.
finished(content='xxx') # Use escape characters \\', \\", and \\n in content part to ensure we can parse the content in normal python string format.

## Note
- Use {language} in `Thought` part.
- Write a small plan and finally summarize your next action (with its target element) in one sentence in `Thought` part.

## User Instruction
{instruction}
"""


# ── UITarsAgent ───────────────────────────────────────────────────────────────

class UITarsAgent:
    """
    UITars / Doubao 推理 Agent。

    - 管理多轮 conversation history（images + responses）
    - 通过 call_vllm_sync 调用任意 OpenAI-compatible 端点
    - predict() 返回 (raw_prediction, action_list)
      action_list 固定为 ["DONE"] / ["WAIT"] / ["FAIL"] / [action_summary_str]
    """

    def __init__(
        self,
        model: str,
        model_type: str,
        max_tokens: int,
        top_p: Optional[float],
        temperature: float,
        max_trajectory_length: Optional[int],
        max_image_history_length: Optional[int],
        use_thinking: bool = True,
        language: str = "Chinese",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.model = model
        self.max_trajectory_length = max_trajectory_length
        self.logger = logger
        self.language = language

        # 多轮历史
        self.thoughts: List[str] = []
        self.actions: List = []
        self.observations: List = []
        self.history_images: List[str] = []
        self.history_responses: List[str] = []

        self.system_prompt = COMPUTER_USE_DOUBAO if use_thinking else COMPUTER_USE_NO_THINKING
        self.action_parse_res_factor = 1000
        self.model_type = model_type
        self.history_n = max_image_history_length or 5
        self.top_p = top_p
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.use_thinking = use_thinking

        # API 连接参数
        # base_url=None → 从 DOUBAO_API_URL 环境变量读取（原始 Doubao 模式）
        # base_url 非空 → 直接使用（vLLM / 任意 OpenAI-compatible 端点）
        self._api_key = api_key
        self._base_url = base_url
        self._use_doubao_thinking_api = (base_url is None)

        self.inference_func = self.inference_with_thinking if use_thinking else self.inference_without_thinking

    def reset(self, _logger=None) -> None:
        global logger
        logger = _logger if _logger is not None else logging.getLogger("uitars.agent")
        self.thoughts = []
        self.actions = []
        self.observations = []
        self.history_images = []
        self.history_responses = []

    def pretty_print_messages(self, messages):
        """Pretty-print，把 base64 图片替换为占位符。"""
        def fmt(msg):
            if not isinstance(msg, dict):
                return str(msg)
            out = {}
            for k, v in msg.items():
                if k == "content" and isinstance(v, list):
                    out[k] = [
                        {**item, "image_url": {"url": "[BASE64_IMAGE_DATA]"}}
                        if item.get("type") == "image_url" else item
                        for item in v
                    ]
                else:
                    out[k] = v
            return out
        return [fmt(m) for m in messages] if isinstance(messages, list) else fmt(messages)

    # ── 推理 ──────────────────────────────────────────────────────────────────

    def _inference(self, messages: List[Dict], thinking_enabled: bool) -> str:
        """
        调用 call_vllm_sync 发起同步推理。

        - Doubao 模式 (base_url=None)：从 DOUBAO_API_KEY / DOUBAO_API_URL 环境变量读取，
          并附加 Doubao 专用 thinking 参数。
        - vLLM 模式  (base_url 非空)：直接使用提供的 base_url / api_key，
          不附加 thinking 参数（vLLM 不支持 Doubao thinking API）。
        """
        from useit_ai_run.llm_utils.unified_client import call_vllm_sync

        api_key = self._api_key or os.environ.get("DOUBAO_API_KEY", "dummy")
        base_url = self._base_url or os.environ.get("DOUBAO_API_URL", "")

        extra_kwargs: Dict = {}
        if self._use_doubao_thinking_api:
            extra_kwargs["thinking"] = {"type": "enabled" if thinking_enabled else "disabled"}

        return call_vllm_sync(
            messages=messages,
            model=self.model,
            base_url=base_url,
            api_key=api_key,
            max_tokens=self.max_tokens,
            top_p=self.top_p,
            temperature=self.temperature,
            **extra_kwargs,
        )

    def inference_with_thinking(self, messages: List[Dict]) -> str:
        return self._inference(messages, thinking_enabled=True)

    def inference_without_thinking(self, messages: List[Dict]) -> str:
        return self._inference(messages, thinking_enabled=False)

    # ── 预测 ──────────────────────────────────────────────────────────────────

    def predict(
        self, task_instruction: str, obs: dict
    ) -> Tuple[Optional[str], List[str]]:
        """
        给定当前观测，返回 (raw_prediction, action_list)。

        action_list:
            ["DONE"]  — 任务已完成
            ["WAIT"]  — 需要等待
            ["FAIL"]  — 推理/解析失败
            [summary] — 普通动作的人类可读摘要（不含 pyautogui 代码）
        """
        self.task_instruction = task_instruction

        assert (
            len(self.observations) == len(self.actions) == len(self.thoughts)
        ), "history arrays length mismatch"

        # 处理截图
        screenshot = obs["screenshot"]
        if isinstance(screenshot, bytes):
            screenshot = base64.b64encode(screenshot).decode("utf-8")

        self.history_images.append(screenshot)
        self.observations.append({"screenshot": screenshot, "accessibility_tree": None})

        if len(self.history_images) > self.history_n:
            self.history_images = self.history_images[-self.history_n:]

        images = self.history_images

        # 构建 messages
        messages = [
            {
                "role": "user",
                "content": [{"type": "text", "text": self.system_prompt.format(
                    instruction=task_instruction,
                    language=self.language,
                )}],
            }
        ]

        image_num = 0
        if self.history_responses:
            for history_idx, history_response in enumerate(self.history_responses):
                if history_idx + self.history_n > len(self.history_responses):
                    messages.append({
                        "role": "user",
                        "content": [{"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{images[image_num]}"
                        }}],
                    })
                    image_num += 1
                messages.append({"role": "assistant", "content": history_response})
        # 当前截图（无论有无历史）
        messages.append({
            "role": "user",
            "content": [{"type": "image_url", "image_url": {
                "url": f"data:image/png;base64,{images[image_num]}"
            }}],
        })

        # 推理 + 解析，最多重试 3 次
        prediction: Optional[str] = None
        parsed_dict: Optional[List[Dict]] = None

        for attempt in range(3):
            try:
                self.logger.info(f"Messages: {self.pretty_print_messages(messages[-1])}")
                prediction = self.inference_func(messages)
                parsed_dict = parse_action_to_structure_output(
                    prediction, self.action_parse_res_factor, 1080, 1920, self.model_type
                )
                break
            except Exception as e:
                self.logger.error(f"Attempt {attempt + 1}/3 failed: {e}")
                prediction = None
                parsed_dict = None

        if prediction is None or parsed_dict is None:
            self.logger.error("Max retry reached, returning FAIL")
            return prediction, ["FAIL"]

        self.history_responses.append(prediction)

        # 提取 thought
        thoughts_str = "".join(
            p["thought"] for p in parsed_dict if p.get("thought")
        )
        if thoughts_str:
            self.thoughts.append(thoughts_str)

        # 检查终止动作
        for p in parsed_dict:
            action_type = p.get("action_type", "")
            if action_type == FINISH_WORD:
                self.actions.append(["DONE"])
                return prediction, ["DONE"]
            elif action_type == WAIT_WORD:
                self.actions.append(["WAIT"])
                return prediction, ["WAIT"]
            elif action_type == ENV_FAIL_WORD:
                self.actions.append(["FAIL"])
                return prediction, ["FAIL"]

        # 普通动作：返回人类可读摘要
        summary = self._action_summary(parsed_dict)
        self.actions.append([summary])
        return prediction, [summary]

    @staticmethod
    def _action_summary(parsed_dict: List[Dict]) -> str:
        """从 parsed_dict 生成简洁的动作摘要字符串（用于日志和 action_desc）。"""
        parts = []
        for p in parsed_dict:
            at = p.get("action_type", "")
            inp = p.get("action_inputs", {})
            box = inp.get("start_box", "")
            if at in ("click", "left_single", "hover"):
                parts.append(f"click({box})")
            elif at == "left_double":
                parts.append(f"double_click({box})")
            elif at == "right_single":
                parts.append(f"right_click({box})")
            elif at == "type":
                text_preview = str(inp.get("content", ""))[:30]
                parts.append(f"type({text_preview!r})")
            elif at == "hotkey":
                parts.append(f"hotkey({inp.get('key', '')})")
            elif at == "scroll":
                parts.append(f"scroll({inp.get('direction', '')}@{box})")
            elif at == "drag":
                parts.append(f"drag({box}->{inp.get('end_box', '')})")
            elif at:
                parts.append(at)
        return " | ".join(parts) if parts else "action"
