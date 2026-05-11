"""
Gemini Computer Use Agent（基于 Google Gemini 2.5 Computer Use API）
完全模仿 OpenAICUA 的代码风格、日志结构、事件流式返回，
使用 Google Generative AI（gemini-2.5-computer-use + computer_use 工具）

参考文档：https://ai.google.dev/gemini-api/docs/computer-use
"""

import json
import os
import base64
from datetime import datetime
from typing import Dict, Any, List, Optional, AsyncGenerator

from dotenv import load_dotenv

# 导入官方 Computer Use SDK (google-genai)
try:
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore
    from google.genai.types import Content, Part  # type: ignore
except ImportError:
    raise ImportError(
        "google-genai SDK is required. Please install it with: pip install google-genai"
    )

load_dotenv()

# 日志目录 - 优先使用系统临时目录（避免 WSL 跨文件系统 I/O 错误）
def _get_log_dir():
    """获取日志目录，优先使用系统临时目录"""
    import tempfile
    
    # 优先使用环境变量指定的目录
    env_log_dir = os.getenv("CUA_LOG_DIR")
    if env_log_dir:
        try:
            os.makedirs(env_log_dir, exist_ok=True)
            return env_log_dir
        except Exception:
            pass
    
    # 其次尝试使用系统临时目录（WSL 下更稳定）
    try:
        temp_log_dir = os.path.join(tempfile.gettempdir(), "cua_logs")
        os.makedirs(temp_log_dir, exist_ok=True)
        return temp_log_dir
    except Exception:
        pass
    
    # 最后尝试使用当前目录下的 logs
    try:
        local_log_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(local_log_dir, exist_ok=True)
        return local_log_dir
    except Exception:
        return None

LOG_DIR = _get_log_dir()


def get_image_size_from_base64(base64_str: str) -> tuple[int, int] | None:
    """
    从 base64 字符串中解码图片并获取尺寸
    
    Args:
        base64_str: base64 编码的图片字符串（可能包含 data:image/...;base64, 前缀）
        
    Returns:
        (width, height) 元组，如果解码失败返回 None
    """
    try:
        import io
        from PIL import Image
        
        # 移除 data URI 前缀（如果存在）
        if "," in base64_str:
            base64_str = base64_str.split(",")[1]
        
        # 解码 base64
        image_data = base64.b64decode(base64_str)
        
        # 使用 PIL 打开图片并获取尺寸
        img = Image.open(io.BytesIO(image_data))
        return img.size
    except Exception as e:
        print(f"[DEBUG] get_image_size_from_base64: Failed to get image size: {e}")
        return None


def denormalize_x(x: int, image_width: int, screen_width: int) -> int:
    """
    Convert normalized x coordinate (0-1000) to actual pixel coordinate.
    
    Args:
        x: 归一化坐标 (0-1000)
        image_width: 发送给 Gemini 的图片宽度（像素）
        screen_width: 原始屏幕宽度（像素）
        
    Returns:
        实际屏幕像素坐标
    """
    # 第一步：归一化坐标 (0-1000) -> 图片像素坐标
    image_pixel_x = int(x / 1000 * image_width)
    # 第二步：图片像素坐标 -> 屏幕像素坐标（考虑图片可能被 resize）
    # 计算缩放比例
    print(image_width)
    print(screen_width)
    scale_ratio = screen_width / image_width
    return int(image_pixel_x * scale_ratio)


def denormalize_y(y: int, image_height: int, screen_height: int) -> int:
    """
    Convert normalized y coordinate (0-1000) to actual pixel coordinate.
    
    Args:
        y: 归一化坐标 (0-1000)
        image_height: 发送给 Gemini 的图片高度（像素）
        screen_height: 原始屏幕高度（像素）
        
    Returns:
        实际屏幕像素坐标
    """
    # 第一步：归一化坐标 (0-1000) -> 图片像素坐标
    image_pixel_y = int(y / 1000 * image_height)
    # 第二步：图片像素坐标 -> 屏幕像素坐标（考虑图片可能被 resize）
    # 计算缩放比例
    scale_ratio = screen_height / image_height
    return int(image_pixel_y * scale_ratio)


def convert_gemini_to_openai_action(
    gemini_action: Dict[str, Any],
    excluded_functions: List[str],
    display_width: int = 1920,
    display_height: int = 1080,
    image_width: Optional[int] = None,
    image_height: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    将 Gemini Computer Use 的函数调用转换为 OpenAI CUA 格式
    
    Args:
        gemini_action: Gemini 返回的 action 字典，包含 function_name 和 args
        excluded_functions: 要排除的函数列表
        display_width: 原始屏幕宽度（像素）
        display_height: 原始屏幕高度（像素）
        image_width: 发送给 Gemini 的图片宽度（像素），如果为 None 则使用 display_width
        image_height: 发送给 Gemini 的图片高度（像素），如果为 None 则使用 display_height
        
    Returns:
        转换后的 OpenAI 格式 action，如果函数被排除则返回 None
        
    Note:
        Gemini Computer Use API 返回的坐标是归一化的 (0-1000)，
        这是基于发送给模型的图片尺寸。需要：
        1. 归一化坐标 (0-1000) -> 图片像素坐标
        2. 图片像素坐标 -> 屏幕像素坐标（考虑图片可能被 resize）
    """
    # 如果没有提供图片尺寸，假设图片尺寸等于屏幕尺寸（未缩放）
    if image_width is None:
        image_width = display_width
    if image_height is None:
        image_height = display_height
    func_name = gemini_action.get("function_name", "")
    args = gemini_action.copy()
    args.pop("function_name", None)
    args.pop("action_type", None)  # 移除旧的 action_type，使用转换后的
    
    # 如果函数在排除列表中，返回 None
    if func_name in excluded_functions:
        return None
    
    # Gemini 函数名到 OpenAI action_type 的映射
    conversion_map = {
        # 点击操作
        "click_at": "click",
        
        # 输入操作
        "type_text_at": "type",
        
        # 滚动操作
        "scroll_at": "scroll",
        
        # 拖拽操作
        "drag_and_drop": "drag",
        
        # 鼠标移动
        "hover_at": "move",
        
        # 按键组合
        "key_combination": "keypress",
        
        # 等待
        "wait_5_seconds": "wait",
    }
    
    # 转换 action_type
    openai_action_type = conversion_map.get(func_name)
    
    if not openai_action_type:
        # 如果不在映射表中，尝试使用原始函数名
        # 或者返回 None（如果是不支持的函数）
        if func_name == "open_web_browser":
            # open_web_browser 通常不需要转换，可以忽略或转换为其他操作
            return None
        # 其他未知函数，保留原始格式但标记为未知
        openai_action_type = func_name
    
    # 构建 OpenAI 格式的 action
    openai_action: Dict[str, Any] = {
        "type": openai_action_type
    }
    
    # 根据不同的 action_type 转换参数
    # 注意：Gemini 返回的坐标是归一化的 (0-1000)，需要转换为实际像素坐标
    if openai_action_type == "click":
        # click_at -> click
        openai_action["button"] = args.get("button", "left")
        # 转换归一化坐标到实际像素坐标（考虑图片可能被 resize）
        normalized_x = args.get("x", 0)
        normalized_y = args.get("y", 0)
        openai_action["x"] = denormalize_x(normalized_x, image_width, display_width)
        openai_action["y"] = denormalize_y(normalized_y, image_height, display_height)
        print(f"[DEBUG] convert_gemini_to_openai_action: click_at normalized ({normalized_x}, {normalized_y}) -> image ({image_width}x{image_height}) -> screen ({display_width}x{display_height}) -> actual ({openai_action['x']}, {openai_action['y']})")
        
    elif openai_action_type == "type":
        # type_text_at -> type
        openai_action["text"] = args.get("text", "")
        # 如果有坐标，转换为实际像素坐标（考虑图片可能被 resize）
        if "x" in args:
            normalized_x = args.get("x", 0)
            openai_action["x"] = denormalize_x(normalized_x, image_width, display_width)
        if "y" in args:
            normalized_y = args.get("y", 0)
            openai_action["y"] = denormalize_y(normalized_y, image_height, display_height)
            
    elif openai_action_type == "scroll":
        # scroll_at -> scroll
        # Gemini 的 scroll_at 可能有 scroll_x, scroll_y 或 scroll_amount
        scroll_x = args.get("scroll_x") or args.get("scroll_amount", 0)
        scroll_y = args.get("scroll_y") or args.get("scroll_amount", 0)
        openai_action["scroll_x"] = scroll_x
        openai_action["scroll_y"] = scroll_y
        # 转换归一化坐标到实际像素坐标（考虑图片可能被 resize）
        if "x" in args:
            normalized_x = args.get("x", 0)
            openai_action["x"] = denormalize_x(normalized_x, image_width, display_width)
        if "y" in args:
            normalized_y = args.get("y", 0)
            openai_action["y"] = denormalize_y(normalized_y, image_height, display_height)
        
    elif openai_action_type == "drag":
        # drag_and_drop -> drag
        openai_action["button"] = args.get("button", "left")
        # 如果有路径，转换为 path 格式并转换坐标（考虑图片可能被 resize）
        if "start_x" in args and "start_y" in args and "end_x" in args and "end_y" in args:
            openai_action["path"] = [
                (denormalize_x(args["start_x"], image_width, display_width), denormalize_y(args["start_y"], image_height, display_height)),
                (denormalize_x(args["end_x"], image_width, display_width), denormalize_y(args["end_y"], image_height, display_height))
            ]
        elif "path" in args:
            # 如果 path 是列表，转换每个点的坐标（考虑图片可能被 resize）
            path = args["path"]
            if isinstance(path, list):
                converted_path = []
                for point in path:
                    if isinstance(point, (list, tuple)) and len(point) >= 2:
                        converted_path.append((
                            denormalize_x(point[0], image_width, display_width),
                            denormalize_y(point[1], image_height, display_height)
                        ))
                    else:
                        converted_path.append(point)
                openai_action["path"] = converted_path
            else:
                openai_action["path"] = path
            
    elif openai_action_type == "move":
        # hover_at -> move
        # 转换归一化坐标到实际像素坐标（考虑图片可能被 resize）
        normalized_x = args.get("x", 0)
        normalized_y = args.get("y", 0)
        openai_action["x"] = denormalize_x(normalized_x, image_width, display_width)
        openai_action["y"] = denormalize_y(normalized_y, image_height, display_height)
        
    elif openai_action_type == "keypress":
        # key_combination -> keypress
        keys = args.get("keys", [])
        if isinstance(keys, str):
            # 如果是字符串，尝试分割
            keys = keys.split("+")
        openai_action["keys"] = keys
        
    elif openai_action_type == "wait":
        # wait_5_seconds -> wait
        seconds = args.get("seconds") or args.get("wait_time", 5)
        openai_action["seconds"] = seconds
        
    else:
        # 未知类型，保留所有原始参数
        openai_action.update(args)
    
    return openai_action


class GeminiCUA:
    """Gemini Computer Use Agent（风格与 OpenAICUA 完全一致）"""

    def __init__(
        self,
        model: str = "gemini-2.5-computer-use-preview-10-2025",   # 使用专门的 computer use 模型
        api_key: Optional[str] = None,
        excluded_predefined_functions: Optional[List[str]] = None,
    ):
        """
        初始化 Gemini CUA
        
        Args:
            model: 使用的模型名称，推荐 "gemini-2.5-computer-use-preview-10-2025"
            api_key: Gemini API key（或从环境变量 GEMINI_API_KEY/GOOGLE_API_KEY 获取）
            excluded_predefined_functions: 要排除的预定义函数列表，例如 ["drag_and_drop"]
                                        如果为 None，将使用默认排除列表
        """
        self.model_name = model
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY or GOOGLE_API_KEY is required.")

        # 默认排除的函数列表
        # 这些函数是浏览器特定的操作，不适合桌面应用场景
        # 如果您的场景是浏览器操作，可以传入空列表覆盖默认值
        default_excluded = [
            "go_back",          # 浏览器后退 - 桌面应用不需要
            "go_forward",      # 浏览器前进 - 桌面应用不需要
            "search",           # 浏览器搜索 - 桌面应用不需要
            "navigate",         # 浏览器导航 - 桌面应用不需要
            "scroll_document",  # 文档滚动 - 使用 scroll_at 代替
            "open_web_browser", # 打开浏览器 - 桌面应用不需要
        ]
        
        # 如果用户提供了排除列表，合并默认列表和用户列表
        if excluded_predefined_functions is not None:
            # 合并并去重
            self.excluded_predefined_functions = list(set(default_excluded + excluded_predefined_functions))
        else:
            # 使用默认排除列表
            self.excluded_predefined_functions = default_excluded

        # 初始化官方 google-genai SDK 客户端
        self.client = genai.Client(api_key=self.api_key)
        print(f"[DEBUG] GeminiCUA: Initialized google-genai Client")

        # Gemini 生成配置（与 OpenAI 尽量保持一致）
        self.generation_config = {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_output_tokens": 8192,
        }

        # Computer Use 工具配置（环境在 generate_action 中动态设置）
        self.use_computer_use = "computer-use" in model.lower()
        
        if self.use_computer_use:
            print(f"[DEBUG] GeminiCUA: Using computer use model: {model}")
            if self.excluded_predefined_functions:
                print(f"[DEBUG] GeminiCUA: Excluded functions: {self.excluded_predefined_functions}")
        else:
            print(f"[DEBUG] GeminiCUA: Using generic model (no computer use): {model}")

    def _generate_with_official_sdk(
        self,
        contents: List[Content],
        log_data: Dict[str, Any],
        tool_calls_list: List[Dict[str, Any]],
        tools_config: types.GenerateContentConfig,
        excluded_functions: List[str],
        display_width: int = 1920,
        display_height: int = 1080,
        image_width: Optional[int] = None,
        image_height: Optional[int] = None,
    ):
        """
        使用官方 google-genai SDK 进行流式生成
        
        Args:
            display_width: 屏幕宽度（像素），用于坐标归一化转换
            display_height: 屏幕高度（像素），用于坐标归一化转换
        """
        reasoning_buffer = ""
        
        print(f"[DEBUG] GeminiCUA: Using official SDK generate_content")
        
        try:
            # 使用官方 SDK 生成内容
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=contents,
                config=tools_config,
            )
            
            print(f"[DEBUG] GeminiCUA: Received response from official SDK")
            
            # 处理响应
            if hasattr(response, 'candidates') and response.candidates:
                for candidate in response.candidates:
                    if hasattr(candidate, 'content') and candidate.content:
                        if hasattr(candidate.content, 'parts'):
                            for part in candidate.content.parts:
                                # 处理文本
                                if hasattr(part, 'text') and part.text:
                                    text = part.text
                                    reasoning_buffer += text
                                    print(f"[DEBUG] GeminiCUA: reasoning_delta: {text[:100]}...")
                                    yield {"type": "reasoning_delta", "content": text}
                                
                                # 处理 function call
                                if hasattr(part, 'function_call') and part.function_call:
                                    fc = part.function_call
                                    func_name = fc.name if hasattr(fc, 'name') else ''
                                    args = dict(fc.args) if hasattr(fc, 'args') else {}
                                    
                                    print(f"[DEBUG] GeminiCUA: function_call: {func_name}, args: {args}")
                                    
                                    # 构建 Gemini 格式的 action（保留原始信息）
                                    gemini_action = {
                                        "function_name": func_name,
                                        "action_type": args.get("action_type") or args.get("action") or func_name,
                                    }
                                    gemini_action.update(args)
                                    gemini_action = {k: v for k, v in gemini_action.items() if v is not None}
                                    
                                    # 转换为 OpenAI 格式（传入屏幕尺寸和图片尺寸以转换归一化坐标）
                                    openai_action = convert_gemini_to_openai_action(
                                        gemini_action,
                                        excluded_functions,
                                        display_width=display_width,
                                        display_height=display_height,
                                        image_width=image_width,
                                        image_height=image_height,
                                    )
                                    
                                    if openai_action is None:
                                        print(f"[DEBUG] GeminiCUA: Function {func_name} is excluded or cannot be converted")
                                        continue
                                    
                                    # 同时保存 Gemini 原始格式和 OpenAI 格式
                                    action = {
                                        "gemini_function": func_name,  # 保留原始函数名
                                        **openai_action  # OpenAI 格式
                                    }
                                    
                                    print(f"[DEBUG] GeminiCUA: tool_call (converted): {action}")
                                    tool_calls_list.append(action)
                                    log_data["events"].append({"tool_call": action})
                                    
                                    yield {"type": "tool_call", "action": action}
            
            # 结束处理
            if reasoning_buffer:
                print(f"[DEBUG] GeminiCUA: reasoning_summary: {reasoning_buffer[:200]}...")
                yield {"type": "reasoning_summary", "content": reasoning_buffer.strip()}
            
            # 检查是否有有效的工具调用
            if not tool_calls_list:
                error_msg = "Gemini 返回的函数调用都被排除或无法转换。请检查任务描述是否明确要求使用桌面应用操作（如 click_at, type_text_at），而不是浏览器操作（如 open_web_browser, navigate）。"
                print(f"[DEBUG] GeminiCUA: {error_msg}")
                log_data["error"] = error_msg
                yield {"type": "error", "content": error_msg}
                return
            
            final_output = {
                "summaries": [reasoning_buffer.strip()] if reasoning_buffer else [],
                "tool_calls": tool_calls_list,
            }
            
            print(f"[DEBUG] GeminiCUA: final_output: summaries={len(final_output['summaries'])}, tool_calls={len(final_output['tool_calls'])}")
            log_data["final_output"] = final_output
            
            yield {"type": "final", "output": final_output}
            yield {"type": "status", "content": "Done"}
            
        except Exception as e:
            error_msg = str(e)
            print(f"[DEBUG] GeminiCUA: Official SDK exception: {e}")
            log_data["error"] = error_msg
            yield {"type": "error", "content": error_msg}
    
    async def generate_action(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        display_width: int = 1024,
        display_height: int = 768,
        environment: str = "windows",
        task_id: Optional[str] = None,
        project_manager: Optional[Any] = None,
        **kwargs,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        与 OpenAICUA 完全相同的流式事件产出：
        - reasoning_delta / reasoning_summary
        - tool_call
        - final
        - status / error
        """

        # ====================== 日志准备 ======================
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        use_project_manager = project_manager is not None
        if use_project_manager:
            log_file = None
        elif LOG_DIR:
            log_dir = os.path.join(LOG_DIR, task_id) if task_id else LOG_DIR
            os.makedirs(log_dir, exist_ok=True)
            log_file = os.path.join(log_dir, f"gemini_cua_{timestamp}.json")
        else:
            log_file = None

        def truncate_images(obj):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k in ("image_url", "data") and isinstance(v, str) and len(v) > 200:
                        obj[k] = f"{v[:100]}...[truncated {len(v)} chars]"
                    else:
                        truncate_images(v)
            elif isinstance(obj, list):
                for item in obj:
                    truncate_images(item)
            return obj

        log_data = {
            "timestamp": timestamp,
            "model": self.model_name,
            "display_width": display_width,
            "display_height": display_height,
            "environment": environment,
            "system_prompt": system[:500] + "..." if system and len(system) > 500 else system,
            "input_messages_count": len(messages),
            "events": [],
            "final_output": None,
            "error": None,
        }

        # ====================== 根据环境调整系统提示词 ======================
        # 如果 environment 是 windows/desktop，在系统提示词中明确说明
        if environment.lower() in ("windows", "desktop", "win"):
            desktop_instruction = """重要：用户要求操作 Windows 桌面应用程序（如记事本、文件资源管理器、AutoCAD 等），而不是浏览器。

请使用以下桌面应用操作函数：
- click_at: 点击屏幕上的某个位置
- type_text_at: 在指定位置输入文本
- scroll_at: 滚动窗口
- key_combination: 按键组合（如 Ctrl+S 保存）

禁止使用以下浏览器相关函数（这些函数已被禁用）：
- open_web_browser: 不要打开浏览器
- navigate: 不要进行浏览器导航
- go_back/go_forward: 不要使用浏览器前进/后退
- search: 不要使用浏览器搜索

请直接操作桌面应用程序，不要尝试打开或使用浏览器。"""
            if system:
                system = f"{system}\n\n{desktop_instruction}"
            else:
                system = f"你是一个可以控制用户电脑的智能助手。{desktop_instruction}"
        
        # ====================== 把 OpenAI messages 转成官方 SDK 格式 ======================
        # 使用 Content 和 Part 对象
        contents = []
        
        # 如果有系统提示词，作为第一条消息
        if system:
            contents.append(Content(
                role="user",
                parts=[Part(text=system)]
            ))
        
        # 提取图片尺寸（用于坐标转换）
        image_width = None
        image_height = None
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            # Gemini 只支持 'user' 和 'model' 角色
            gemini_role = "model" if role == "assistant" else "user"
            
            parts = []
            
            if isinstance(content, str):
                parts.append(Part(text=content))
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, str):
                        parts.append(Part(text=item))
                    elif isinstance(item, dict):
                        if item.get("type") == "text":
                            parts.append(Part(text=item.get("text", "")))
                        elif item.get("type") in ("image_url", "input_image"):
                            # 处理图片
                            url = item.get("image_url", "")
                            if isinstance(url, dict):
                                url = url.get("url", "")
                            
                            if url.startswith("data:"):
                                # base64 图片 - 提取图片尺寸和 MIME 类型
                                if image_width is None or image_height is None:
                                    img_size = get_image_size_from_base64(url)
                                    if img_size:
                                        image_width, image_height = img_size
                                        print(f"[DEBUG] GeminiCUA: Extracted image size from base64: {image_width}x{image_height}")
                                
                                # 解析 data URI 格式: data:image/png;base64,<base64_data>
                                # 或直接是 base64 字符串
                                if "," in url:
                                    # 有 data URI 前缀
                                    mime_type = "image/png"  # 默认
                                    if "data:" in url and ";" in url:
                                        mime_part = url.split(";")[0]
                                        if mime_part.startswith("data:"):
                                            mime_type = mime_part[5:]  # 移除 "data:" 前缀
                                    base64_data = url.split(",")[1]
                                else:
                                    # 直接是 base64 字符串（没有 data URI 前缀）
                                    mime_type = "image/png"  # 默认，可以根据实际情况调整
                                    base64_data = url
                                
                                # 使用 Part.from_bytes() 方法传递图片数据（官方推荐方式）
                                try:
                                    # 将 base64 字符串解码为字节
                                    image_bytes = base64.b64decode(base64_data)
                                    
                                    # 打印上传的 base64 图片信息
                                    base64_length = len(base64_data)
                                    estimated_image_size = len(image_bytes)
                                    print(f"[DEBUG] GeminiCUA: 📸 Uploading image to Gemini:")
                                    print(f"  - MIME Type: {mime_type}")
                                    print(f"  - Base64 Length: {base64_length:,} characters")
                                    print(f"  - Image Size: {estimated_image_size:,} bytes ({estimated_image_size/1024:.2f} KB)")
                                    if image_width and image_height:
                                        print(f"  - Image Dimensions: {image_width}x{image_height} pixels")
                                    
                                    # 使用 Part.from_bytes() 方法（官方示例方式）
                                    parts.append(Part.from_bytes(
                                        data=image_bytes,
                                        mime_type=mime_type
                                    ))
                                    print(f"[DEBUG] GeminiCUA: ✅ Successfully added image to parts using Part.from_bytes()")
                                except Exception as e:
                                    print(f"[DEBUG] GeminiCUA: ❌ Failed to create Part with from_bytes: {e}")
                                    import traceback
                                    traceback.print_exc()
                                    # 回退到文本描述
                                    parts.append(Part(text=f"[Image: base64 data (failed to add: {e})]"))
                            else:
                                # HTTP URL - Gemini SDK 可能不支持直接 URL，需要下载后转换为 base64
                                print(f"[DEBUG] GeminiCUA: HTTP URL not supported, skipping: {url}")
                                parts.append(Part(text=f"[Image URL: {url} (not supported)]"))
            
            if parts:
                contents.append(Content(
                    role=gemini_role,
                    parts=parts
                ))
        
        # 如果没有提取到图片尺寸，使用屏幕尺寸（假设图片未缩放）
        if image_width is None:
            image_width = display_width
        if image_height is None:
            image_height = display_height
        print(f"[DEBUG] GeminiCUA: Using image size for coordinate conversion: {image_width}x{image_height} (screen: {display_width}x{display_height})")

        # ====================== 开始流式对话 ======================
        try:
            print(f"[DEBUG] GeminiCUA.generate_action: model={self.model_name}")
            print(f"[DEBUG] GeminiCUA.generate_action: display_width={display_width}, display_height={display_height}, environment={environment}")
            print(f"[DEBUG] GeminiCUA.generate_action: contents has {len(contents)} messages")
            
            # 初始化变量
            reasoning_buffer = ""
            tool_calls_list = []
            
            # 根据 environment 参数动态创建工具配置
            if self.use_computer_use:
                # 根据环境类型选择对应的 Environment
                # 注意：根据官方文档，可能只有 ENVIRONMENT_BROWSER 可用
                # 但我们可以根据 environment 参数调整提示词
                env_type = types.Environment.ENVIRONMENT_BROWSER
                
                # 如果 environment 是 windows/desktop，在系统提示词中说明
                if environment.lower() in ("windows", "desktop", "win"):
                    # 对于桌面应用，仍然使用浏览器环境，但在提示词中说明
                    print(f"[DEBUG] GeminiCUA: Environment is {environment}, using browser but will instruct for desktop apps")
                
                # 创建 ComputerUse 配置
                computer_use_config = types.ComputerUse(
                    environment=env_type
                )
                
                # 如果有排除的函数列表，添加到配置中
                if self.excluded_predefined_functions:
                    computer_use_config.excluded_predefined_functions = self.excluded_predefined_functions
                    print(f"[DEBUG] GeminiCUA: Excluding predefined functions: {self.excluded_predefined_functions}")
                
                tools_config = types.GenerateContentConfig(
                    tools=[
                        types.Tool(
                            computer_use=computer_use_config
                        )
                    ]
                )
                
                print(f"[DEBUG] GeminiCUA: Using official SDK for computer_use tool with environment={environment}")
                for event in self._generate_with_official_sdk(
                    contents, log_data, tool_calls_list, tools_config, self.excluded_predefined_functions,
                    display_width=display_width,
                    display_height=display_height,
                    image_width=image_width,
                    image_height=image_height,
                ):
                    yield event
            else:
                # 普通模型（不使用 computer use）
                print(f"[DEBUG] GeminiCUA: Using standard model (no computer use)")
                # 这里可以添加普通模型的调用逻辑
                yield {"type": "error", "content": "Non-computer-use models not yet implemented"}
                return
            
            # 处理完成，保存日志
            try:
                if use_project_manager and project_manager:
                    saved_path = project_manager.write_cua_node_log(log_data)
                    print(f"[DEBUG] GeminiCUA: log saved via ProjectManager to {saved_path}")
                elif log_file:
                    with open(log_file, "w", encoding="utf-8") as f:
                        json.dump(log_data, f, ensure_ascii=False, indent=2)
                    print(f"[DEBUG] GeminiCUA: log saved to {log_file}")
            except Exception as e:
                print(f"[DEBUG] GeminiCUA: failed to save log: {e}")
            return

        except Exception as e:
            error_msg = str(e)
            print(f"[DEBUG] GeminiCUA: EXCEPTION: {e}")
            log_data["error"] = error_msg
            yield {"type": "error", "content": error_msg}
        finally:
            # 写入日志文件（非阻塞，失败不影响主流程）
            try:
                if use_project_manager and project_manager:
                    # 使用 ProjectManager 保存日志
                    saved_path = project_manager.write_cua_node_log(log_data)
                    print(f"[DEBUG] GeminiCUA: log saved via ProjectManager to {saved_path}")
                elif log_file:
                    # 使用传统方式保存日志
                    with open(log_file, "w", encoding="utf-8") as f:
                        json.dump(log_data, f, ensure_ascii=False, indent=2)
                    print(f"[DEBUG] GeminiCUA: log saved to {log_file}")
            except OSError as e:
                # 捕获 I/O 错误（如 [Errno 5] 跨文件系统问题）
                print(f"[DEBUG] GeminiCUA: failed to save log (I/O error): {e}")
            except Exception as e:
                print(f"[DEBUG] GeminiCUA: failed to save log: {e}")