"""
OpenAIClaudeAgent

Claude agent via OpenAI-compatible proxy (e.g. xi-ai).
Drop-in replacement for AnthropicAgent inside Claude4OpusBenchmarkPlanner.

Same public interface:
    predict(task_instruction, obs) -> (reasonings: str, actions: list | None)
    reset()
    self.messages  (JSON-serializable list, saved/restored by planner)
"""

import base64
import io
import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image

logger = logging.getLogger("openai_claude_agent")

# ── System prompts for OpenAI function-calling format ─────────────────────────
# These replace the Anthropic-specific SYSTEM_PROMPT_WINDOWS / SYSTEM_PROMPT.
# Key difference: explicitly instruct the model to ALWAYS call the `computer`
# function — never reply with plain text instead of a tool call.

_SYSTEM_PROMPT_WINDOWS = """\
You are a computer-use agent controlling a Windows desktop.

RULES — follow exactly:
1. You MUST call the `computer` function for EVERY response. Never reply with \
plain text instead of a tool call.
2. The screen coordinate space is 1280×720 pixels.
3. YOUR FIRST ACTION MUST ALWAYS be `computer(action="screenshot")` so you can \
see the current state of the screen. Do NOT call `done` or any other action \
before you have taken at least one screenshot.
4. After observing the screenshot, take the single most appropriate next action \
toward the task objective.
5. Only call `computer(action="done")` after you have VERIFIED through a \
screenshot that the task objective has been fully achieved.
6. If the task is impossible to complete, call `computer(action="fail")`.
"""

_SYSTEM_PROMPT_UBUNTU = """\
You are a computer-use agent controlling an Ubuntu desktop.

RULES — follow exactly:
1. You MUST call the `computer` function for EVERY response. Never reply with \
plain text instead of a tool call.
2. The screen coordinate space is 1280×720 pixels.
3. YOUR FIRST ACTION MUST ALWAYS be `computer(action="screenshot")` so you can \
see the current state of the screen. Do NOT call `done` or any other action \
before you have taken at least one screenshot.
4. After observing the screenshot, take the single most appropriate next action \
toward the task objective.
5. Only call `computer(action="done")` after you have VERIFIED through a \
screenshot that the task objective has been fully achieved.
6. If the task is impossible to complete, call `computer(action="fail")`.
"""

API_RETRY_TIMES    = 500
API_RETRY_INTERVAL = 5

# ── CUA tool schema (OpenAI function format) ──────────────────────────────────
_CUA_TOOL = {
    "type": "function",
    "function": {
        "name": "computer",
        "description": (
            "Control the computer display. "
            "Always take a screenshot first to observe the current state, "
            "then interact with the UI elements you see."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "screenshot", "left_click", "right_click", "double_click",
                        "middle_click", "mouse_move", "left_click_drag",
                        "type", "key", "scroll", "wait", "done", "fail",
                    ],
                    "description": "The action to perform.",
                },
                "coordinate": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "[x, y] pixel coordinate in 1280×720 space.",
                },
                "start_coordinate": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Start [x, y] for left_click_drag.",
                },
                "text": {
                    "type": "string",
                    "description": (
                        "Text to type (for 'type') "
                        "or key combo (for 'key', e.g. 'ctrl+c', 'enter')."
                    ),
                },
                "scroll_direction": {
                    "type": "string",
                    "enum": ["up", "down", "left", "right"],
                },
                "scroll_amount": {
                    "type": "integer",
                    "description": "Number of scroll ticks (default 3).",
                },
            },
            "required": ["action"],
        },
    },
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _resize_to_1280x720(img_bytes: bytes) -> bytes:
    """Resize image bytes to 1280×720 PNG. Returns original on failure."""
    try:
        with Image.open(io.BytesIO(img_bytes)) as img:
            if img.size == (1280, 720) and img_bytes[:8] == b'\x89PNG\r\n\x1a\n':
                return img_bytes
            resized = img.resize((1280, 720), Image.LANCZOS)
            buf = io.BytesIO()
            resized.convert("RGB").save(buf, format="PNG")
            return buf.getvalue()
    except Exception as exc:
        logger.warning(f"[OpenAIClaudeAgent] resize failed: {exc}")
        return img_bytes


def _trim_old_images(messages: List[Dict], keep_n: int) -> None:
    """
    Remove base64 image_url blocks from older messages, keeping only
    the most recent keep_n images across the whole history.
    Operates in-place.
    """
    if not keep_n:
        return
    # Collect (msg_idx, content_idx) for every image_url block
    positions: List[Tuple[int, int]] = []
    for mi, msg in enumerate(messages):
        content = msg.get("content")
        if isinstance(content, list):
            for ci, block in enumerate(content):
                if isinstance(block, dict) and block.get("type") == "image_url":
                    positions.append((mi, ci))
    to_remove = len(positions) - keep_n
    for mi, ci in positions[:max(to_remove, 0)]:
        messages[mi]["content"][ci] = {
            "type": "text",
            "text": "[screenshot removed]",
        }


# ── Main class ────────────────────────────────────────────────────────────────

class OpenAIClaudeAgent:
    """
    Claude agent via OpenAI-compatible proxy.

    Usage
    -----
    agent = OpenAIClaudeAgent(
        model="claude-opus-4-6-thinking",
        api_key="sk-...",
        base_url="https://api.xi-ai.cn/v1",
        platform="Windows",
        max_tokens=16000,
        no_thinking=False,
    )
    reasonings, actions = agent.predict(task_instruction, {"screenshot": png_bytes})
    """

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str,
        platform: str = "Windows",
        max_tokens: int = 16000,
        only_n_most_recent_images: Optional[int] = 10,
        no_thinking: bool = False,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
    ):
        from openai import OpenAI
        self._client = OpenAI(api_key=api_key, base_url=base_url, max_retries=0)
        self.model = model
        self.platform = platform
        self.max_tokens = max_tokens
        self.only_n_most_recent_images = only_n_most_recent_images
        self.no_thinking = no_thinking
        self.temperature = temperature
        self.top_p = top_p
        self.messages: List[Dict] = []

    def reset(self, _logger=None, *args, **kwargs) -> None:
        self.messages = []
        logger.info("[OpenAIClaudeAgent] reset.")

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _system_prompt(self) -> str:
        return _SYSTEM_PROMPT_WINDOWS if self.platform == "Windows" else _SYSTEM_PROMPT_UBUNTU

    def _call_api(self, messages_with_system: List[Dict]) -> Any:
        kwargs: Dict[str, Any] = {
            "model":      self.model,
            "max_tokens": self.max_tokens,
            "messages":   messages_with_system,
            "tools":      [_CUA_TOOL],
            "tool_choice": "required",   # model MUST call the computer function
        }
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        if self.top_p is not None:
            kwargs["top_p"] = self.top_p
        if not self.no_thinking:
            kwargs["extra_body"] = {
                "thinking": {"type": "enabled", "budget_tokens": 2048}
            }

        for attempt in range(API_RETRY_TIMES):
            try:
                resp = self._client.chat.completions.create(**kwargs)
                logger.info(f"[OpenAIClaudeAgent] response received (attempt {attempt+1})")
                return resp
            except Exception as e:
                logger.warning(
                    f"[OpenAIClaudeAgent] API error (attempt {attempt+1}/{API_RETRY_TIMES}): {e}"
                )
                if attempt < API_RETRY_TIMES - 1:
                    time.sleep(API_RETRY_INTERVAL)
                else:
                    raise
        return None

    # ── Public predict() ──────────────────────────────────────────────────────

    def predict(
        self,
        task_instruction: str,
        obs: Optional[Dict] = None,
        system: Any = None,           # ignored; kept for interface parity
    ) -> Tuple[Optional[str], Optional[List[Dict]]]:
        """
        One planning step.

        Parameters
        ----------
        task_instruction : str
            Full task + objective string built by the planner.
        obs : dict with key "screenshot" (PNG bytes at any resolution)

        Returns
        -------
        (reasonings, actions)
            reasonings : str  (thinking content or text response)
            actions    : list of action dicts  |  None on hard failure
        """
        # Resize screenshot to 1280×720 PNG
        screenshot_bytes: Optional[bytes] = None
        if obs and "screenshot" in obs:
            screenshot_bytes = _resize_to_1280x720(obs["screenshot"])

        # ── Reset if history ended with a terminal action ─────────────────────
        # (prevents model from being stuck in a "done/fail" loop when history
        #  is restored from a previous run that ended mid-task)
        if self.messages:
            last_msg = self.messages[-1]
            if last_msg.get("role") == "assistant":
                last_tool_calls = last_msg.get("tool_calls", [])
                _terminal = {"done", "fail"}
                if last_tool_calls and all(
                    json.loads(tc.get("function", {}).get("arguments", "{}")).get("action")
                    in _terminal
                    for tc in last_tool_calls
                ):
                    logger.info(
                        "[OpenAIClaudeAgent] History ended with terminal action — resetting."
                    )
                    self.messages = []

        # ── Build message history ─────────────────────────────────────────────
        if not self.messages:
            # First turn: screenshot + task instruction
            if screenshot_bytes is None:
                logger.error("[OpenAIClaudeAgent] First call requires a screenshot.")
                return None, None
            b64 = base64.b64encode(screenshot_bytes).decode()
            self.messages.append({
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                    {"type": "text", "text": task_instruction},
                ],
            })
        else:
            # Subsequent turns: add tool results for last assistant's tool_calls
            last = self.messages[-1]
            if last.get("role") == "assistant":
                tool_calls = last.get("tool_calls", [])
                b64 = base64.b64encode(screenshot_bytes).decode() if screenshot_bytes else None
                for i, tc in enumerate(tool_calls):
                    is_last = (i == len(tool_calls) - 1)
                    content: List[Dict] = [{"type": "text", "text": "Success"}]
                    if is_last and b64:
                        content.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"},
                        })
                    self.messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": content,
                    })

        # Trim old screenshots to stay within context limits
        if self.only_n_most_recent_images:
            _trim_old_images(self.messages, self.only_n_most_recent_images)

        # System prompt prepended at call time (not stored in self.messages)
        full_messages = [
            {"role": "system", "content": self._system_prompt()},
            *self.messages,
        ]

        # ── API call ──────────────────────────────────────────────────────────
        try:
            resp = self._call_api(full_messages)
        except Exception as e:
            logger.exception(f"[OpenAIClaudeAgent] API call failed: {e}")
            return None, None

        if resp is None:
            return None, None

        choice = resp.choices[0]
        msg = choice.message
        raw_text = msg.content or ""
        reasoning = getattr(msg, "reasoning_content", None) or ""

        logger.info(
            f"[OpenAIClaudeAgent] finish={choice.finish_reason}  "
            f"tool_calls={len(msg.tool_calls or [])}  "
            f"has_reasoning={bool(reasoning)}"
        )

        # ── Persist assistant message (plain dicts for JSON serialization) ────
        assistant_dict: Dict[str, Any] = {"role": "assistant", "content": raw_text}
        if msg.tool_calls:
            assistant_dict["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        self.messages.append(assistant_dict)

        # ── Parse actions ─────────────────────────────────────────────────────
        if "[INFEASIBLE]" in raw_text:
            logger.info("[OpenAIClaudeAgent] [INFEASIBLE] detected → FAIL")
            return reasoning or raw_text, [{"action_type": "FAIL", "raw_response": raw_text}]

        if msg.tool_calls:
            actions = []
            for tc in msg.tool_calls:
                try:
                    inp = json.loads(tc.function.arguments)
                except Exception:
                    inp = {}
                actions.append({
                    "name":        tc.function.name,
                    "input":       inp,
                    "id":          tc.id,
                    "action_type": "tool_use",
                    "raw_response": raw_text,
                })
            logger.info(f"[OpenAIClaudeAgent] actions: {actions}")
            return reasoning, actions

        # No tool calls → model finished
        logger.info("[OpenAIClaudeAgent] No tool_calls → DONE")
        return reasoning or raw_text, [{"action_type": "DONE", "raw_response": raw_text}]
