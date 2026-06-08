"""
GPT53CodexAgent

GPT-5.3-Codex agent via OpenAI-compatible API (e.g. xi-ai proxy).
Follows the same structural pattern as Qwen3VLAgent:
  - Maintains separate thoughts / actions / observations / responses / screenshots lists
  - predict() returns (response_text, pyautogui_code)
  - Message history uses interleaved user(screenshot) / assistant(response) turns

Key difference from Qwen3VLAgent:
  - Image is resized to exactly 1920×1080 (no smart_resize).
  - Coordinates are always absolute pixel in the 1920×1080 model space.
  - _call_llm() uses native OpenAI function calling (tools= + tool_choice="required")
    and synthesises a <tool_call> XML block from msg.tool_calls so that
    parse_response() works unchanged.
"""

import base64
import json
import logging
import time
import os
from io import BytesIO
from typing import Dict, List, Optional, Tuple

import openai
from PIL import Image

logger = logging.getLogger("desktopenv.gpt53codex_agent")

MAX_RETRY_TIMES = 5

# Image dimensions the model sees (fixed, no smart-resize)
_MODEL_IMG_W = 1920
_MODEL_IMG_H = 1080


def encode_image(image_content: bytes) -> str:
    return base64.b64encode(image_content).decode("utf-8")


def process_image(image_bytes: bytes) -> str:
    """
    Resize image to exactly 1920×1080 for GPT-5.3-Codex.
    No smart-resize — always outputs exactly 1920×1080 PNG.
    Returns base64-encoded string.
    """
    image = Image.open(BytesIO(image_bytes))
    resized = image.resize((_MODEL_IMG_W, _MODEL_IMG_H), Image.LANCZOS)
    buffer = BytesIO()
    resized.convert("RGB").save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


# ── Native OpenAI function-calling schema ─────────────────────────────────────

_CUA_TOOL: Dict = {
    "type": "function",
    "function": {
        "name": "computer_use",
        "description": (
            "Control the computer display using mouse and keyboard. "
            "Coordinates are absolute pixel values in a 1920×1080 screen."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "key", "type", "mouse_move", "left_click", "left_click_drag",
                        "right_click", "middle_click", "double_click", "scroll",
                        "wait", "terminate",
                    ],
                    "description": "The action to perform.",
                },
                "keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Key names to press (required for action=key).",
                },
                "text": {
                    "type": "string",
                    "description": "Text to type (required for action=type).",
                },
                "coordinate": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Absolute [x, y] pixel coordinates for mouse actions.",
                },
                "pixels": {
                    "type": "number",
                    "description": "Scroll amount in pixels.",
                },
                "time": {
                    "type": "number",
                    "description": "Duration in seconds (required for action=wait).",
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "failure"],
                    "description": "Task completion status (for action=terminate).",
                },
            },
            "required": ["action"],
        },
    },
}


class GPT53CodexAgent:

    def __init__(
        self,
        platform: str = "ubuntu",
        model: str = "gpt-5.3-codex",
        max_tokens: int = 5000,
        top_p: float = 0.9,
        temperature: float = 0.0,
        action_space: str = "pyautogui",
        observation_type: str = "screenshot",
        history_n: int = 4,
        add_thought_prefix: bool = False,
        # OpenAI-compatible endpoint (None → fall back to env vars)
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        self.platform = platform
        self.model = model
        self.max_tokens = max_tokens
        self.top_p = top_p
        self.temperature = temperature
        self.action_space = action_space
        self.observation_type = observation_type
        self.history_n = history_n
        self.add_thought_prefix = add_thought_prefix
        self._base_url = base_url
        self._api_key = api_key

        assert action_space in ["pyautogui"], "Invalid action space"
        assert observation_type in ["screenshot"], "Invalid observation type"

        self.thoughts = []
        self.actions = []
        self.observations = []
        self.responses = []
        self.screenshots = []

    def predict(self, instruction: str, obs: Dict) -> Tuple[str, List[str]]:
        """
        Predict the next action based on the current observation.
        Returns (response_text, pyautogui_code).
        Mirrors Qwen3VLAgent.predict() structure exactly.
        """
        screenshot_bytes = obs["screenshot"]

        image = Image.open(BytesIO(screenshot_bytes))
        orig_width, orig_height = image.size
        print(f"Original screen resolution: {orig_width}x{orig_height}")

        processed_image = process_image(screenshot_bytes)
        print(f"Processed image resolution: {_MODEL_IMG_W}x{_MODEL_IMG_H}")

        self.screenshots.append(processed_image)

        current_step = len(self.actions)
        history_start_idx = max(0, current_step - self.history_n)

        previous_actions = []
        for i in range(history_start_idx):
            if i < len(self.actions):
                previous_actions.append(f"Step {i+1}: {self.actions[i]}")
        previous_actions_str = (
            "\n".join(previous_actions) if previous_actions else "None"
        )

        # ── System prompt (concise; tool schema is passed natively via tools=) ─
        system_prompt = (
            "You are a computer-use agent controlling a desktop.\n"
            f"The screen coordinate space is {_MODEL_IMG_W}×{_MODEL_IMG_H} pixels. "
            "Use absolute pixel coordinates.\n"
            "You MUST call the `computer_use` function for EVERY response."
        )

        instruction_prompt = (
            f"Please generate the next move according to the UI screenshot, "
            f"instruction and previous actions.\n\n"
            f"Instruction: {instruction}\n\n"
            f"Previous actions:\n{previous_actions_str}"
        )

        # ── Build message history (same pattern as Qwen3VLAgent) ─────────────
        messages = [
            {
                "role": "system",
                "content": system_prompt,
            }
        ]

        history_len = min(self.history_n, len(self.responses))
        if history_len > 0:
            history_responses = self.responses[-history_len:]
            history_screenshots = self.screenshots[-history_len - 1:-1]

            for idx in range(history_len):
                if idx < len(history_screenshots):
                    screenshot_b64 = history_screenshots[idx]
                    img_url = f"data:image/png;base64,{screenshot_b64}"
                    if idx == 0:
                        messages.append({
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": img_url}},
                                {"type": "text", "text": instruction_prompt},
                            ],
                        })
                    else:
                        messages.append({
                            "role": "user",
                            "content": [
                                {"type": "image_url", "image_url": {"url": img_url}},
                            ],
                        })

                messages.append({
                    "role": "assistant",
                    "content": history_responses[idx],
                })

            curr_img_url = f"data:image/png;base64,{processed_image}"
            messages.append({
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": curr_img_url}},
                ],
            })
        else:
            curr_img_url = f"data:image/png;base64,{processed_image}"
            messages.append({
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": curr_img_url}},
                    {"type": "text", "text": instruction_prompt},
                ],
            })

        # Debug: save messages before sending
        try:
            draft_dir = "./draft/message_cache"
            os.makedirs(draft_dir, exist_ok=True)
            with open(os.path.join(draft_dir, f"messages_step_{current_step}.json"), "w") as f:
                json.dump(messages, f)
        except Exception:
            pass

        response = self._call_llm(messages)

        logger.info(f"GPT53Codex Output: {response}")

        self.responses.append(response)

        low_level_instruction, pyautogui_code = self.parse_response(
            response, orig_width, orig_height
        )

        logger.info(f"Low level instruction: {low_level_instruction}")
        logger.info(f"Pyautogui code: {pyautogui_code}")

        self.actions.append(low_level_instruction)

        return response, pyautogui_code

    def parse_response(
        self,
        response: str,
        original_width: int = None,
        original_height: int = None,
    ) -> Tuple[str, List[str]]:
        """
        Parse LLM response and convert to low-level action + pyautogui code.
        Coordinates are absolute pixels in 1920×1080 model space;
        mapped to original screen pixels here.
        """
        low_level_instruction = ""
        pyautogui_code: List[str] = []

        if response is None or not response.strip():
            return low_level_instruction, pyautogui_code

        def adjust_coordinates(x: float, y: float) -> Tuple[int, int]:
            if not (original_width and original_height):
                return int(x), int(y)
            # Absolute pixel in 1920×1080 → original screen pixels
            return (
                int(x * original_width / _MODEL_IMG_W),
                int(y * original_height / _MODEL_IMG_H),
            )

        def process_tool_call(json_str: str) -> None:
            try:
                tool_call = json.loads(json_str)
                if tool_call.get("name") != "computer_use":
                    return
                args = tool_call["arguments"]
                action = args["action"]

                if action in ("left_click", "right_click", "middle_click",
                              "double_click", "triple_click", "mouse_move",
                              "left_click_drag"):
                    coord = args.get("coordinate")
                    if coord:
                        x, y = coord
                        adj_x, adj_y = adjust_coordinates(x, y)
                        pyautogui_map = {
                            "left_click":      f"pyautogui.click({adj_x}, {adj_y})",
                            "right_click":     f"pyautogui.rightClick({adj_x}, {adj_y})",
                            "middle_click":    f"pyautogui.middleClick({adj_x}, {adj_y})",
                            "double_click":    f"pyautogui.doubleClick({adj_x}, {adj_y})",
                            "triple_click":    f"pyautogui.doubleClick({adj_x}, {adj_y})",
                            "mouse_move":      f"pyautogui.moveTo({adj_x}, {adj_y})",
                            "left_click_drag": f"pyautogui.dragTo({adj_x}, {adj_y}, duration=0.5)",
                        }
                        pyautogui_code.append(pyautogui_map[action])
                    else:
                        pyautogui_code.append("pyautogui.click()")

                elif action == "type":
                    text = args.get("text", "")
                    pyautogui_code.append(f"pyautogui.typewrite('{text}')")

                elif action == "key":
                    keys = args.get("keys", [])
                    if isinstance(keys, list):
                        keys = [str(k).strip() for k in keys]
                    keys_str = ", ".join(f"'{k}'" for k in keys)
                    if len(keys) > 1:
                        pyautogui_code.append(f"pyautogui.hotkey({keys_str})")
                    else:
                        pyautogui_code.append(f"pyautogui.press({keys_str})")

                elif action == "scroll":
                    pixels = args.get("pixels", 0)
                    pyautogui_code.append(f"pyautogui.scroll({pixels})")

                elif action == "wait":
                    pyautogui_code.append("WAIT")

                elif action == "terminate":
                    pyautogui_code.append("DONE")

            except (json.JSONDecodeError, KeyError) as e:
                logger.error(f"Failed to parse tool call: {e}")

        # ── Line-by-line XML parser (same as Qwen3VLAgent) ────────────────────
        lines = response.split("\n")
        inside_tool_call = False
        current_tool_call: List[str] = []

        for line in lines:
            line = line.strip()
            if not line:
                continue

            if line.lower().startswith("action:"):
                if not low_level_instruction:
                    low_level_instruction = line.split("Action:", 1)[-1].strip()
                continue

            if line.startswith("<tool_call>"):
                # Handle single-line <tool_call>...</tool_call>
                if "</tool_call>" in line:
                    content = line[len("<tool_call>"):line.rfind("</tool_call>")].strip()
                    if content:
                        process_tool_call(content)
                else:
                    inside_tool_call = True
                continue
            elif line.startswith("</tool_call>"):
                if current_tool_call:
                    process_tool_call("\n".join(current_tool_call))
                    current_tool_call = []
                inside_tool_call = False
                continue

            if inside_tool_call:
                current_tool_call.append(line)
                continue

            # Fallback: bare JSON line
            if line.startswith("{") and line.endswith("}"):
                try:
                    obj = json.loads(line)
                    if "name" in obj and "arguments" in obj:
                        process_tool_call(line)
                except json.JSONDecodeError:
                    pass

        if current_tool_call:
            process_tool_call("\n".join(current_tool_call))

        if not low_level_instruction and pyautogui_code:
            action_type = pyautogui_code[0].split(".", 1)[1].split("(", 1)[0]
            low_level_instruction = f"Performing {action_type} action"

        return low_level_instruction, pyautogui_code

    def _call_llm(self, messages: List[Dict]) -> str:
        """
        Call GPT-5.3-Codex via native OpenAI function calling.

        Uses tools=[_CUA_TOOL] + tool_choice="required" so the model always
        returns the action via msg.tool_calls.  The tool call is then
        synthesised into a <tool_call>...</tool_call> XML block so that
        parse_response() works unchanged (same as Qwen3VLAgent's XML flow).
        """
        base_url = self._base_url or os.environ.get("OPENAI_BASE_URL", "https://api.xi-ai.cn/v1")
        api_key = self._api_key or os.environ.get("OPENAI_API_KEY", "")
        client = openai.OpenAI(base_url=base_url, api_key=api_key)

        for attempt in range(1, MAX_RETRY_TIMES + 1):
            logger.info(
                f"[GPT53Codex] Calling model: {self.model} "
                f"(attempt {attempt}/{MAX_RETRY_TIMES})"
            )
            try:
                resp = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=[_CUA_TOOL],
                    tool_choice="required",
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    top_p=self.top_p,
                )
                msg = resp.choices[0].message
                content = msg.content or ""

                # Synthesise <tool_call> XML from native tool_calls so that
                # parse_response() can extract pyautogui_code unchanged.
                if msg.tool_calls:
                    tc = msg.tool_calls[0]
                    try:
                        args = json.loads(tc.function.arguments)
                    except (json.JSONDecodeError, TypeError):
                        args = {}
                    tc_json = json.dumps({"name": tc.function.name, "arguments": args})
                    synthesised = f"<tool_call>\n{tc_json}\n</tool_call>"
                    return f"{content}\n{synthesised}".strip() if content else synthesised

                return content

            except Exception as e:
                logger.error(f"[GPT53Codex] Error calling model: {e}")
                if attempt < MAX_RETRY_TIMES:
                    time.sleep(5)
                    continue
                break
        return ""

    def reset(self, _logger=None):
        global logger
        logger = (
            _logger if _logger is not None
            else logging.getLogger("desktopenv.gpt53codex_agent")
        )
        self.thoughts = []
        self.actions = []
        self.observations = []
        self.responses = []
        self.screenshots = []
