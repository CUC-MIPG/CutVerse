"""
KimiBenchmarkPlanner

Adapts KimiAgent to the BenchmarkPlanner / UnifiedAutonomousPlanner interface so it
can be used as a drop-in replacement inside the benchmark pipeline. Structurally it
follows uitars15_planner.UITarsBenchmarkPlanner (and gpt_53_codex_planner) so that
agent.py / handler_v2.py need zero changes.

Pre-processing
--------------
- Reads the screenshot file → raw bytes, normalises to PNG, resizes to the model
  image size (KimiAgent.screen_size, default 1920×1080).
- Builds a single instruction string from task_description + milestone_objective
  (KimiAgent manages its own multi-turn history internally).

Post-processing
---------------
KimiAgent.predict() returns ``(response, pyautogui_actions, other_cot)`` where
``pyautogui_actions`` is either a special control token list (``["DONE"]`` /
``["WAIT"]`` / ``["FAIL"]``) or a single-element list containing a *pyautogui code
string* with **absolute pixel coordinates** (already projected to KimiAgent.screen_size
by kimi_agent.project_coordinate_to_absolute_scale).

We parse that pyautogui code into the unified ``computer_use`` action space using the
converter logic in this module (``_parse_pyautogui_code``), then map it to
DeviceAction-compatible dicts and scale the coordinates from the model image space
(KimiAgent.screen_size) to the real screen resolution (get_screen_resolution()).

Coordinate note
---------------
Kimi outputs pyautogui code. For *relative* coordinate_type the model emits values in
[0, 1] which kimi_agent multiplies by screen_size → absolute pixels in model image
space. The planner then scales:
    x_px = x_model × screen_w / model_w
    y_px = y_model × screen_h / model_h
Output CoordinateSystem is always SCREEN_PIXEL.
"""

from __future__ import annotations

import ast
import asyncio
import json
import os
import re
import struct
import warnings
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple, Union

from ....models import (
    CoordinateSystem,
    PlanCompleteEvent,
    ReasoningDeltaEvent,
    UnifiedCompleteEvent,
    UnifiedPlannerOutput,
    get_screen_resolution,
)
from .kimi_agent import KimiAgent

try:
    from useit_ai_run.utils.logger_utils import LoggerUtils
    _logger = LoggerUtils(component_name="KimiBenchmarkPlanner").logger
except Exception:
    import logging
    _logger = logging.getLogger("KimiBenchmarkPlanner")


# ════════════════════════════════════════════════════════════════════════════
#  pyautogui code → 统一 computer_use action space 转换器
#
#  下列函数改写自项目提供的 Kimi action-space converter（去掉了 rollout 专用的
#  ActionSpaceConverter 注册逻辑），保持映射规则不变：
#
#    click(x, y)              → left_click      (coordinate=[x, y])
#    click(x, y, button=...)  → right_click / middle_click
#    doubleClick(x, y)        → double_click
#    tripleClick(x, y)        → triple_click
#    rightClick(x, y)         → right_click
#    middleClick(x, y)        → middle_click
#    moveTo(x, y[, dur])      → mouse_move
#    dragTo(x, y[, dur, btn]) → drag
#    scroll(n[, x, y])        → scroll (+ 可选 mouse_move)
#    hscroll(n[, x, y])       → scroll(direction="horizontal") (+ 可选 mouse_move)
#    typewrite/write(text)    → type ([+ press(return) when enter=True])
#    hotkey(k1, k2, ...)      → hotkey
#    press(key)               → press
#    keyDown/keyUp(key)       → key_down / key_up（连续序列合并为 press / hotkey）
#    sleep(n)                 → wait
#    mouseDown()/mouseUp()    → mouse_down / mouse_up
#    WAIT / computer.wait()   → wait
#    DONE / terminate(success)→ finished (status=success)
#    FAIL / terminate(failure)→ finished (status=failure)
# ════════════════════════════════════════════════════════════════════════════


def _extract_typewrite_text_fallback(code_str: str) -> Optional[str]:
    """正则提取三引号包裹的 typewrite/write 文本（ast 解析失败时的兜底）。"""
    m = re.match(
        r'pyautogui\.(?:typewrite|write)\(\s*"""(.*?)"""\s*(?:,\s*[^)]*)?\)\s*$',
        code_str,
        re.DOTALL,
    )
    if m:
        return m.group(1)

    m = re.match(
        r"pyautogui\.(?:typewrite|write)\(\s*'''(.*?)'''\s*(?:,\s*[^)]*)?\)\s*$",
        code_str,
        re.DOTALL,
    )
    if m:
        return m.group(1)

    return None


def _merge_keydown_keyup_to_hotkey(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """将连续的 keyDown/keyUp 序列合并为 press（单键）或 hotkey（多键）。"""
    if len(results) < 2:
        return results

    merged: List[Dict[str, Any]] = []
    key_buffer: List[Dict[str, Any]] = []

    def _flush_key_buffer():
        if not key_buffer:
            return

        down_keys: List[str] = []
        up_keys = set()
        for item in key_buffer:
            action = item["arguments"]["action"]
            key = item["arguments"]["keys"][0]
            if action == "key_down":
                down_keys.append(key)
            elif action == "key_up":
                up_keys.add(key)

        down_keys_set = set(down_keys)
        if down_keys and down_keys_set == up_keys:
            if len(down_keys) == 1:
                merged.append({
                    "name": "computer_use",
                    "arguments": {"action": "press", "keys": down_keys}
                })
            else:
                merged.append({
                    "name": "computer_use",
                    "arguments": {"action": "hotkey", "keys": down_keys}
                })
        else:
            merged.extend(key_buffer)

        key_buffer.clear()

    for item in results:
        action = item.get("arguments", {}).get("action", "")
        if action in ("key_down", "key_up"):
            key_buffer.append(item)
        else:
            _flush_key_buffer()
            merged.append(item)

    _flush_key_buffer()

    return merged


def _parse_pyautogui_code(code_str: str) -> List[Dict[str, Any]]:
    """将一段 pyautogui 代码字符串解析为结构化 computer_use tool_call 列表。"""
    results: List[Dict[str, Any]] = []
    code_str = code_str.strip()

    if not code_str:
        return results

    # ── 特殊控制动作 ──────────────────────────────────────────────
    code_lower = code_str.lower().strip()
    if code_lower == "wait":
        return [{"name": "computer_use", "arguments": {"action": "wait", "time": 5}}]
    if code_lower == "done":
        return [{"name": "computer_use", "arguments": {"action": "finished", "status": "success"}}]
    if code_lower == "fail":
        return [{"name": "computer_use", "arguments": {"action": "finished", "status": "failure"}}]

    if "computer.wait" in code_lower:
        wait_time: Union[int, float] = 5
        m_wait = re.search(r'computer\.wait\(\s*(\d+(?:\.\d+)?)\s*\)', code_str)
        if m_wait:
            wait_time = float(m_wait.group(1))
        return [{"name": "computer_use", "arguments": {"action": "wait", "time": wait_time}}]
    if "computer.terminate" in code_lower:
        if "success" in code_lower:
            return [{"name": "computer_use", "arguments": {"action": "finished", "status": "success"}}]
        else:
            return [{"name": "computer_use", "arguments": {"action": "finished", "status": "failure"}}]

    # subtask.report(status=...) → subtask_completed（workflow_guided rollout 残留）
    m_subtask = re.search(
        r"\bsubtask\.report\s*\(\s*status\s*=\s*['\"]{1,3}([A-Za-z_]+)['\"]{1,3}\s*\)",
        code_str,
    )
    if m_subtask:
        status = m_subtask.group(1).strip().lower()
        return [{
            "name": "computer_use",
            "arguments": {"action": "subtask_completed", "status": status},
        }]

    # 策略 1: ast.parse 整段解析（正确处理三引号多行 typewrite 等）
    try:
        results = _parse_via_ast(code_str)
        if results:
            return _merge_keydown_keyup_to_hotkey(results)
    except Exception:
        pass

    # 策略 2: 逐行解析
    results = _parse_line_by_line(code_str)
    return _merge_keydown_keyup_to_hotkey(results)


def _parse_via_ast(code_str: str) -> List[Dict[str, Any]]:
    """用 AST 解析整段代码，提取所有 pyautogui.xxx(...) 调用。"""
    results: List[Dict[str, Any]] = []
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(code_str)
    except SyntaxError:
        return results

    for node in ast.walk(tree):
        if not isinstance(node, ast.Expr):
            continue
        call = node.value
        if not isinstance(call, ast.Call):
            continue
        func = call.func
        if not (isinstance(func, ast.Attribute) and
                isinstance(func.value, ast.Name) and
                func.value.id == "pyautogui"):
            continue

        func_name = func.attr
        try:
            pos_args = [ast.literal_eval(a) for a in call.args]
            kw_args = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
        except Exception:
            if func_name in ("typewrite", "write"):
                text = _extract_typewrite_text_fallback(code_str)
                if text is not None:
                    tc = _map_pyautogui_call(func_name, [text], {})
                    if tc:
                        if isinstance(tc, list):
                            results.extend(tc)
                        else:
                            results.append(tc)
            continue

        tc = _map_pyautogui_call(func_name, pos_args, kw_args)
        if tc:
            if isinstance(tc, list):
                results.extend(tc)
            else:
                results.append(tc)

    return results


def _parse_line_by_line(code_str: str) -> List[Dict[str, Any]]:
    """逐行解析 pyautogui 调用（多条单行调用组合，如 keyDown + keyUp）。"""
    results: List[Dict[str, Any]] = []
    lines = code_str.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("#"):
            i += 1
            continue

        if re.match(r'pyautogui\.(?:typewrite|write)\s*\(', line) and ('"""' in line or "'''" in line):
            combined = line
            delim = '"""' if '"""' in line else "'''"
            triple_count = combined.count(delim)
            while triple_count < 2 and i + 1 < len(lines):
                i += 1
                combined += "\n" + lines[i]
                triple_count = combined.count(delim)
            tc = _parse_single_statement(combined)
            if tc:
                results.extend(tc)
            i += 1
            continue

        m = re.match(r'pyautogui\.(\w+)\((.*)\)\s*$', line, re.DOTALL)
        if not m:
            i += 1
            continue

        func_name = m.group(1)
        args_str = m.group(2).strip()

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                parsed = ast.parse(f"func({args_str})").body[0].value
                pos_args = [ast.literal_eval(a) for a in parsed.args]
                kw_args = {kw.arg: ast.literal_eval(kw.value) for kw in parsed.keywords}
        except Exception:
            i += 1
            continue

        tc = _map_pyautogui_call(func_name, pos_args, kw_args)
        if tc:
            if isinstance(tc, list):
                results.extend(tc)
            else:
                results.append(tc)

        i += 1

    return results


def _parse_single_statement(stmt: str) -> List[Dict[str, Any]]:
    """解析单条 pyautogui 语句（可能是多行三引号 typewrite）。"""
    stmt = stmt.strip()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            tree = ast.parse(stmt)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Expr):
                continue
            call = node.value
            if not isinstance(call, ast.Call):
                continue
            func = call.func
            if not (isinstance(func, ast.Attribute) and
                    isinstance(func.value, ast.Name) and
                    func.value.id == "pyautogui"):
                continue
            func_name = func.attr
            pos_args = [ast.literal_eval(a) for a in call.args]
            kw_args = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
            tc = _map_pyautogui_call(func_name, pos_args, kw_args)
            if tc:
                return tc if isinstance(tc, list) else [tc]
            return []
    except Exception:
        pass

    text = _extract_typewrite_text_fallback(stmt)
    if text is not None:
        tc = _map_pyautogui_call("typewrite", [text], {})
        if tc:
            return tc if isinstance(tc, list) else [tc]

    return []


def _map_pyautogui_call(
    func_name: str,
    pos_args: List[Any],
    kw_args: Dict[str, Any],
) -> Optional[Union[Dict[str, Any], List[Dict[str, Any]]]]:
    """将单个 pyautogui 函数调用映射为结构化 computer_use tool_call。"""
    n_pos = len(pos_args)

    def _make(action: str, **kwargs: Any) -> Dict[str, Any]:
        return {"name": "computer_use", "arguments": {"action": action, **kwargs}}

    def _get_xy() -> Optional[List[int]]:
        x = kw_args.get("x", pos_args[0] if n_pos > 0 else None)
        y = kw_args.get("y", pos_args[1] if n_pos > 1 else None)
        if x is not None and y is not None:
            return [int(round(float(x))), int(round(float(y)))]
        return None

    # ── click ──────────────────────────────────────────────────────
    if func_name == "click":
        assert n_pos in (0, 2, 3), (
            f"click: expected 0/2/3 pos args, got {n_pos}. "
            f"pos_args={pos_args}, kw_args={kw_args}"
        )
        coord = _get_xy()
        button = kw_args.get("button", "left")
        if button == "right":
            return _make("right_click", coordinate=coord) if coord else _make("right_click")
        elif button == "middle":
            return _make("middle_click", coordinate=coord) if coord else _make("middle_click")
        else:
            return _make("left_click", coordinate=coord) if coord else _make("left_click")

    if func_name == "doubleClick":
        assert n_pos in (0, 2), f"doubleClick: expected 0/2 pos args, got {n_pos}. pos_args={pos_args}"
        coord = _get_xy()
        return _make("double_click", coordinate=coord) if coord else _make("double_click")

    if func_name == "tripleClick":
        assert n_pos in (0, 2), f"tripleClick: expected 0/2 pos args, got {n_pos}. pos_args={pos_args}"
        coord = _get_xy()
        return _make("triple_click", coordinate=coord) if coord else _make("triple_click")

    if func_name == "rightClick":
        assert n_pos in (0, 2), f"rightClick: expected 0/2 pos args, got {n_pos}. pos_args={pos_args}"
        coord = _get_xy()
        return _make("right_click", coordinate=coord) if coord else _make("right_click")

    if func_name == "middleClick":
        assert n_pos in (0, 2), f"middleClick: expected 0/2 pos args, got {n_pos}. pos_args={pos_args}"
        coord = _get_xy()
        return _make("middle_click", coordinate=coord) if coord else _make("middle_click")

    # ── moveTo ─────────────────────────────────────────────────────
    if func_name == "moveTo":
        assert n_pos in (2, 3), f"moveTo: expected 2-3 pos args, got {n_pos}. pos_args={pos_args}"
        coord = _get_xy()
        return _make("mouse_move", coordinate=coord) if coord else None

    # ── dragTo ─────────────────────────────────────────────────────
    if func_name == "dragTo":
        assert n_pos in (2, 3, 4), (
            f"dragTo: expected 2-4 pos args, got {n_pos}. pos_args={pos_args}, kw_args={kw_args}"
        )
        coord = _get_xy()
        if coord:
            return _make("drag", coordinate=coord)
        return None

    # ── scroll ─────────────────────────────────────────────────────
    if func_name == "scroll":
        assert n_pos in (1, 2, 3), f"scroll: expected 1-3 pos args, got {n_pos}. pos_args={pos_args}"
        clicks = pos_args[0] if pos_args else kw_args.get("clicks", 0)
        if n_pos == 3:
            coord = [int(round(float(pos_args[1]))), int(round(float(pos_args[2])))]
            return [
                _make("mouse_move", coordinate=coord),
                _make("scroll", pixels=int(clicks)),
            ]
        if n_pos == 2 and isinstance(pos_args[1], (list, tuple)) and len(pos_args[1]) == 2:
            coord = [int(round(float(pos_args[1][0]))), int(round(float(pos_args[1][1])))]
            return [
                _make("mouse_move", coordinate=coord),
                _make("scroll", pixels=int(clicks)),
            ]
        return _make("scroll", pixels=int(clicks))

    # ── hscroll ────────────────────────────────────────────────────
    if func_name == "hscroll":
        assert n_pos in (1, 2, 3), f"hscroll: expected 1-3 pos args, got {n_pos}. pos_args={pos_args}"
        clicks = pos_args[0] if pos_args else kw_args.get("clicks", 0)
        if n_pos == 3:
            coord = [int(round(float(pos_args[1]))), int(round(float(pos_args[2])))]
            return [
                _make("mouse_move", coordinate=coord),
                _make("scroll", pixels=int(clicks), direction="horizontal"),
            ]
        if n_pos == 2 and isinstance(pos_args[1], (list, tuple)) and len(pos_args[1]) == 2:
            coord = [int(round(float(pos_args[1][0]))), int(round(float(pos_args[1][1])))]
            return [
                _make("mouse_move", coordinate=coord),
                _make("scroll", pixels=int(clicks), direction="horizontal"),
            ]
        return _make("scroll", pixels=int(clicks), direction="horizontal")

    # ── typewrite / write ──────────────────────────────────────────
    if func_name in ("typewrite", "write"):
        assert n_pos <= 2, (
            f"typewrite/write: expected 0-2 pos args, got {n_pos}. pos_args={pos_args}, kw_args={kw_args}"
        )
        if pos_args:
            text = pos_args[0]
        else:
            text = kw_args.get("message", kw_args.get("string", ""))
        result = _make("type", text=str(text))
        if kw_args.get("enter", False):
            return [result, _make("press", keys=["return"])]
        return result

    # ── hotkey ─────────────────────────────────────────────────────
    if func_name == "hotkey":
        assert n_pos >= 1, f"hotkey: expected >=1 pos args, got {n_pos}. pos_args={pos_args}"
        if n_pos == 1 and isinstance(pos_args[0], list):
            keys = [str(k) for k in pos_args[0]]
        else:
            keys = [str(k) for k in pos_args]
        if keys:
            return _make("hotkey", keys=keys)
        return None

    # ── press ──────────────────────────────────────────────────────
    if func_name == "press":
        assert n_pos in (1,), f"press: expected 1 pos arg, got {n_pos}. pos_args={pos_args}"
        key = pos_args[0] if pos_args else kw_args.get("key", "")
        if isinstance(key, list):
            return _make("press", keys=[str(k) for k in key])
        return _make("press", keys=[str(key)])

    # ── keyDown / keyUp ────────────────────────────────────────────
    if func_name == "keyDown":
        assert n_pos == 1, f"keyDown: expected 1 pos arg, got {n_pos}. pos_args={pos_args}"
        key = pos_args[0] if pos_args else ""
        return _make("key_down", keys=[str(key)])

    if func_name == "keyUp":
        assert n_pos == 1, f"keyUp: expected 1 pos arg, got {n_pos}. pos_args={pos_args}"
        key = pos_args[0] if pos_args else ""
        return _make("key_up", keys=[str(key)])

    # ── sleep → wait ───────────────────────────────────────────────
    if func_name == "sleep":
        assert n_pos in (0, 1), f"sleep: expected 0-1 pos args, got {n_pos}. pos_args={pos_args}"
        t = pos_args[0] if pos_args else kw_args.get("secs", 1)
        return _make("wait", time=float(t))

    # ── mouseDown / mouseUp ────────────────────────────────────────
    if func_name == "mouseDown":
        assert n_pos == 0, f"mouseDown: expected 0 pos args, got {n_pos}. pos_args={pos_args}"
        return _make("mouse_down")

    if func_name == "mouseUp":
        assert n_pos == 0, f"mouseUp: expected 0 pos args, got {n_pos}. pos_args={pos_args}"
        return _make("mouse_up")

    warnings.warn(
        f"_map_pyautogui_call: unrecognized pyautogui function '{func_name}' "
        f"with pos_args={pos_args}, kw_args={kw_args}",
        stacklevel=2,
    )
    return None


# ── Key alias normalisation (pyautogui → local engine keyboard.py) ───────────
_KEY_ALIAS_MAP: Dict[str, str] = {
    "meta":    "win",
    "super":   "win",
    "command": "win",
    "cmd":     "win",
    "return":  "enter",
    "del":     "delete",
    "esc":     "escape",
    "ctrl_l":  "ctrl",
    "ctrl_r":  "ctrl",
    "alt_l":   "alt",
    "alt_r":   "alt",
    "shift_l": "shift",
    "shift_r": "shift",
    "page_up":   "pageup",
    "page_down": "pagedown",
}


def _normalize_key(k: str) -> str:
    return _KEY_ALIAS_MAP.get(str(k).lower(), str(k).lower())


# ── 统一 computer_use action → DeviceAction dict（含坐标缩放）────────────────

# 在这些动作上不应携带坐标（避免误把上一次坐标带入）
_CONTROL_ACTIONS = {"finished", "wait", "subtask_completed", "key_down", "key_up", "press", "hotkey", "type"}


def _unified_to_device_actions(
    unified: List[Dict[str, Any]],
    model_w: int,
    model_h: int,
    screen_w: int,
    screen_h: int,
) -> List[Dict[str, Any]]:
    """
    将 _parse_pyautogui_code 的输出（computer_use action 列表，坐标在 model 图像空间）
    转换为 DeviceAction 兼容的 dict 列表，坐标缩放到真实屏幕像素。
    """
    def _scale(coord: List[int]) -> Tuple[int, int]:
        x, y = coord[0], coord[1]
        sx = int(round(x * screen_w / model_w)) if model_w else int(x)
        sy = int(round(y * screen_h / model_h)) if model_h else int(y)
        return sx, sy

    out: List[Dict[str, Any]] = []
    last_xy: Optional[Tuple[int, int]] = None  # 用于 dragTo 推断起点（moveTo + dragTo 模式）

    for item in unified:
        args = item.get("arguments", {})
        if not isinstance(args, dict):
            continue
        action = args.get("action", "")
        coord = args.get("coordinate")
        sx = sy = None
        if coord and len(coord) >= 2:
            sx, sy = _scale(coord)

        if action == "left_click":
            d = {"action_type": "click"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "right_click":
            d = {"action_type": "right_click"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "middle_click":
            d = {"action_type": "middle_click"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "double_click":
            d = {"action_type": "double_click"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "triple_click":
            # ActionType 无 triple_click，退化为 double_click（避免被解析成 stop）
            d = {"action_type": "double_click"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "mouse_move":
            d = {"action_type": "move"}
            if sx is not None:
                d["x"], d["y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "drag":
            # pyautogui.dragTo 只给出终点；起点取上一坐标（通常是前一个 moveTo）
            d: Dict[str, Any] = {"action_type": "drag"}
            if sx is not None:
                start = last_xy if last_xy is not None else (sx, sy)
                d["x"], d["y"] = start[0], start[1]
                d["end_x"], d["end_y"] = sx, sy
                last_xy = (sx, sy)
            out.append(d)
        elif action == "mouse_down":
            out.append({"action_type": "mouse_down"})
        elif action == "mouse_up":
            out.append({"action_type": "mouse_up"})
        elif action == "scroll":
            pixels = int(args.get("pixels", 0) or 0)
            direction = args.get("direction", "")
            d = {"action_type": "scroll"}
            if direction == "horizontal":
                d["scroll_x"] = pixels if pixels else 5
            else:
                # pyautogui: 正数向上滚动；执行层 scroll_y 负数=向上
                d["scroll_y"] = int(-pixels) if pixels else -5
            out.append(d)
        elif action == "type":
            out.append({"action_type": "type", "text": str(args.get("text", ""))})
        elif action == "press":
            keys = args.get("keys", [])
            key = _normalize_key(keys[0]) if keys else ""
            out.append({"action_type": "key", "key": key})
        elif action == "hotkey":
            keys = [_normalize_key(k) for k in args.get("keys", [])]
            out.append({"action_type": "hotkey", "keys": keys})
        elif action == "key_down":
            keys = args.get("keys", [])
            out.append({"action_type": "key_down", "key": _normalize_key(keys[0]) if keys else ""})
        elif action == "key_up":
            keys = args.get("keys", [])
            out.append({"action_type": "key_up", "key": _normalize_key(keys[0]) if keys else ""})
        elif action == "wait":
            t = args.get("time", 3)
            out.append({"action_type": "wait", "duration_ms": int(float(t) * 1000)})
        elif action in ("finished", "subtask_completed"):
            out.append({"action_type": "stop"})
        # 其它未知 action 静默忽略

    return out


# ── Image helpers ─────────────────────────────────────────────────────────────

_PNG_SIG = b'\x89PNG\r\n\x1a\n'


def _resize_to_model_size(img_bytes: bytes, model_w: int, model_h: int) -> bytes:
    """将截图 resize 到模型图像尺寸（KimiAgent.screen_size），失败返回原图。"""
    try:
        import io as _io
        from PIL import Image as _PIL_Image
        with _PIL_Image.open(_io.BytesIO(img_bytes)) as _img:
            w, h = _img.size
            if w == model_w and h == model_h:
                if img_bytes[:8] == _PNG_SIG:
                    return img_bytes
                _buf = _io.BytesIO()
                _img.convert("RGB").save(_buf, format="PNG")
                return _buf.getvalue()
            _resized = _img.resize((model_w, model_h), _PIL_Image.LANCZOS)
            _buf = _io.BytesIO()
            _resized.convert("RGB").save(_buf, format="PNG")
            return _buf.getvalue()
    except Exception as exc:
        _logger.warning(f"[KimiBenchmarkPlanner] Failed to resize image: {exc}")
        return img_bytes


def _extract_thought(response: Any, other_cot: Dict[str, Any]) -> str:
    """从 other_cot / 原始 response 中提取 thought 文本。"""
    thought = (other_cot or {}).get("thought") or ""
    if thought:
        return str(thought).strip()
    if isinstance(response, dict):
        return str(response.get("reasoning_content") or response.get("content") or "").strip()
    if isinstance(response, str):
        return response.strip()
    return ""


# ── Main adapter class ────────────────────────────────────────────────────────

class KimiBenchmarkPlanner:
    """
    Wraps KimiAgent so it exposes the same plan() / plan_streaming() interface
    as BenchmarkPlanner / UnifiedAutonomousPlanner. Mirrors UITarsBenchmarkPlanner.
    """

    def __init__(
        self,
        agent: KimiAgent,
        os_name: str = "Windows",
        node_id: str = "",
        local_benchmark_dir: Optional[str] = None,
    ):
        self.agent = agent
        self.os_name = os_name
        self.node_id = node_id
        self._local_benchmark_dir = local_benchmark_dir

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def reset(self) -> None:
        """Reset the agent's internal history (call between tasks)."""
        self.agent.observations = []
        self.agent.actions = []
        self.agent.cots = []

    def set_node_id(self, node_id: str) -> None:
        self.node_id = node_id

    # ── Model image size (KimiAgent.screen_size) ──────────────────────────────

    @property
    def _model_size(self) -> Tuple[int, int]:
        size = getattr(self.agent, "screen_size", (1920, 1080)) or (1920, 1080)
        return int(size[0]), int(size[1])

    # ── Local history persistence ─────────────────────────────────────────────

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """从本地 benchmark 目录恢复 KimiAgent 状态（actions/cots/observations）。"""
        def _reset_agent():
            self.agent.observations = []
            self.agent.actions = []
            self.agent.cots = []

        json_path = os.path.join(self._local_benchmark_dir, "kimi_history.json")
        if not os.path.exists(json_path):
            _logger.info("[KimiBenchmarkPlanner] No local history found, starting fresh.")
            _reset_agent()
            return 0

        try:
            with open(json_path, "r", encoding="utf-8") as f:
                history = json.load(f)
        except Exception as exc:
            _logger.warning(f"[KimiBenchmarkPlanner] Failed to read history JSON: {exc}")
            _reset_agent()
            return 0

        self.agent.actions = history.get("actions", [])
        self.agent.cots = history.get("cots", [])

        model_w, model_h = self._model_size

        images_dir = os.path.join(self._local_benchmark_dir, "images")
        if os.path.exists(images_dir):
            image_files = sorted(
                f for f in os.listdir(images_dir) if f.lower().endswith(".png")
            )
        else:
            image_files = []
        step_count = len(image_files)

        # observations 长度需与 actions 对齐；仅最近 max_image_history_length 张需要真实字节
        hist_n = max(1, int(getattr(self.agent, "max_image_history_length", 3)))
        recent_set = set(image_files[-hist_n:])
        observations: List[Dict[str, Any]] = []
        for fname in image_files:
            if fname in recent_set:
                fpath = os.path.join(images_dir, fname)
                try:
                    with open(fpath, "rb") as f:
                        img_bytes = _resize_to_model_size(f.read(), model_w, model_h)
                    observations.append({"screenshot": img_bytes})
                    continue
                except Exception as exc:
                    _logger.warning(
                        f"[KimiBenchmarkPlanner] Could not read history image {fname}: {exc}"
                    )
            observations.append({"screenshot": None})

        # 对齐长度（以 actions 为准，防止某步落盘不一致导致越界）
        n = min(len(self.agent.actions), len(self.agent.cots), len(observations))
        self.agent.actions = self.agent.actions[:n]
        self.agent.cots = self.agent.cots[:n]
        self.agent.observations = observations[:n]

        _logger.info(
            f"[KimiBenchmarkPlanner] Loaded local history: step_count={step_count}, "
            f"actions={len(self.agent.actions)}, cots={len(self.agent.cots)}, "
            f"observations={len(self.agent.observations)}"
        )
        return step_count

    def _save_history_local(self, screenshot_bytes: bytes, step_count: int) -> None:
        """落盘当前截图 + kimi_history.json（actions / cots）。"""
        images_dir = os.path.join(self._local_benchmark_dir, "images")
        os.makedirs(images_dir, exist_ok=True)

        new_step = step_count + 1
        image_dst = os.path.join(images_dir, f"image_{new_step:03d}.png")
        with open(image_dst, "wb") as _f:
            _f.write(screenshot_bytes)

        all_image_keys = [
            os.path.join(images_dir, f"image_{i:03d}.png")
            for i in range(1, new_step + 1)
        ]

        history_dict: Dict[str, Any] = {
            "step_count": new_step,
            "actions": self.agent.actions,
            "cots": self.agent.cots,
            "history_image_keys": all_image_keys,
        }

        json_path = os.path.join(self._local_benchmark_dir, "kimi_history.json")
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(history_dict, f, ensure_ascii=False, indent=2)

        _logger.info(
            f"[KimiBenchmarkPlanner] Saved local history: step_count={new_step}, "
            f"actions={len(self.agent.actions)}, image_keys={len(all_image_keys)}"
        )

    # ── Core plan() ──────────────────────────────────────────────────────────

    async def plan(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,  # interface parity, unused
        history_md: str = "",                          # Kimi manages its own history
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> UnifiedPlannerOutput:
        if not os.path.exists(screenshot_path):
            raise ValueError(f"[KimiBenchmarkPlanner] Screenshot not found: {screenshot_path}")

        model_w, model_h = self._model_size

        # LOAD — restore agent history before each step
        if self._local_enabled:
            loop = asyncio.get_event_loop()
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0

        with open(screenshot_path, "rb") as f:
            screenshot_bytes = f.read()

        # ── Detect original dimensions, normalise to PNG, resize to model size ──
        img_w, img_h = model_w, model_h
        try:
            import io as _io
            from PIL import Image as _PIL_Image
            with _PIL_Image.open(_io.BytesIO(screenshot_bytes)) as _img:
                img_w, img_h = _img.size
        except ImportError:
            if screenshot_bytes[:8] == _PNG_SIG:
                try:
                    img_w = struct.unpack(">I", screenshot_bytes[16:20])[0]
                    img_h = struct.unpack(">I", screenshot_bytes[20:24])[0]
                except Exception:
                    pass
        except Exception as exc:
            _logger.warning(f"[Benchmark] Failed to detect image dimensions: {exc}")

        screenshot_bytes = _resize_to_model_size(screenshot_bytes, model_w, model_h)

        instruction = self._build_instruction(
            task_description, milestone_objective, knowledge_context
        )
        obs = {"screenshot": screenshot_bytes}

        _logger.info(
            f"[KimiBenchmarkPlanner] predict() — instruction[:80]: {instruction[:80]!r}, "
            f"orig_img={img_w}x{img_h}, model_img={model_w}x{model_h}"
        )

        loop = asyncio.get_event_loop()
        response, pyautogui_actions, other_cot = await loop.run_in_executor(
            None, self.agent.predict, instruction, obs
        )

        # SAVE — persist updated history after each step
        if self._local_enabled:
            try:
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None, self._save_history_local, screenshot_bytes, step_count
                )
            except Exception as exc:
                _logger.warning(f"[KimiBenchmarkPlanner] Local history save failed: {exc}")

        return self._to_unified_output(response, pyautogui_actions, other_cot, model_w, model_h)

    # ── Streaming interface (Kimi doesn't stream; yield result at once) ───────

    async def plan_streaming(
        self,
        screenshot_path: str,
        task_description: str,
        milestone_objective: str,
        guidance_steps: Optional[List[str]] = None,
        history_md: str = "",
        knowledge_context: str = "",
        log_dir: Optional[str] = None,
        attached_files_content: str = "",
    ) -> AsyncGenerator[Dict[str, Any], None]:
        yield {"type": "status", "content": "Kimi planning...", "mode": "kimi"}

        output = await self.plan(
            screenshot_path=screenshot_path,
            task_description=task_description,
            milestone_objective=milestone_objective,
            guidance_steps=guidance_steps,
            history_md=history_md,
            knowledge_context=knowledge_context,
            log_dir=log_dir,
            attached_files_content=attached_files_content,
        )

        if output.reasoning:
            yield ReasoningDeltaEvent(content=output.reasoning, source="planner").to_dict()

        yield PlanCompleteEvent(planner_output=output.to_planner_output()).to_dict()
        yield UnifiedCompleteEvent(unified_output=output, token_usage={}).to_dict()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _build_instruction(
        self,
        task_description: str,
        milestone_objective: str,
        knowledge_context: str,
    ) -> str:
        parts: List[str] = []
        if task_description:
            parts.append(f"Task: {task_description}")
        if milestone_objective:
            parts.append(f"Current Objective: {milestone_objective}")
        if knowledge_context:
            parts.append(f"Knowledge: {knowledge_context}")
        return "\n".join(parts) if parts else "Complete the task."

    def _to_unified_output(
        self,
        response: Any,
        pyautogui_actions: List[str],
        other_cot: Dict[str, Any],
        model_w: int,
        model_h: int,
    ) -> UnifiedPlannerOutput:
        """Convert KimiAgent.predict() return values to UnifiedPlannerOutput."""
        thought = _extract_thought(response, other_cot)
        screen_w, screen_h = get_screen_resolution()
        _logger.info(
            f"[Benchmark] Test Coordinate: screen=({screen_w}x{screen_h})  model=({model_w}x{model_h})"
        )

        # ── Special terminal / error states ──────────────────────────────────
        if not pyautogui_actions or pyautogui_actions == ["FAIL"]:
            _logger.warning("[KimiBenchmarkPlanner] agent returned FAIL / no actions")
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought,
                next_action_description="Agent failed",
                is_milestone_completed=False,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if pyautogui_actions == ["DONE"]:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought,
                next_action_description="Task completed",
                is_milestone_completed=True,
                actions=[{"action_type": "stop"}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        if pyautogui_actions == ["WAIT"]:
            return UnifiedPlannerOutput(
                observation="",
                reasoning=thought,
                next_action_description="Waiting",
                is_milestone_completed=False,
                actions=[{"action_type": "wait", "duration_ms": 5000}],
                coordinate_system=CoordinateSystem.SCREEN_PIXEL,
            )

        # ── Normal action: parse pyautogui code → device actions ──────────────
        device_action_dicts: List[Dict[str, Any]] = []
        try:
            for code_str in pyautogui_actions:
                if not isinstance(code_str, str):
                    continue
                unified = _parse_pyautogui_code(code_str)
                device_action_dicts.extend(
                    _unified_to_device_actions(unified, model_w, model_h, screen_w, screen_h)
                )
        except Exception as exc:
            _logger.warning(f"[KimiBenchmarkPlanner] Failed to parse pyautogui code: {exc}")

        if not device_action_dicts:
            device_action_dicts = [{"action_type": "stop"}]

        action_desc = (other_cot or {}).get("action", "")
        if not action_desc and pyautogui_actions:
            first = pyautogui_actions[0]
            action_desc = first.splitlines()[0][:120] if isinstance(first, str) else ""

        _is_stop = any(d.get("action_type") == "stop" for d in device_action_dicts)

        return UnifiedPlannerOutput(
            observation="",
            reasoning=thought,
            next_action_description=action_desc if not _is_stop else "Task completed",
            is_milestone_completed=_is_stop,
            actions=device_action_dicts,
            coordinate_system=CoordinateSystem.SCREEN_PIXEL,
        )
