import os
import base64
from openai import OpenAI
from typing import Optional

# LangChain imports for streaming
try:
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import SystemMessage, HumanMessage
    from langchain_core.callbacks import BaseCallbackHandler
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    print("Warning: LangChain not available, streaming features disabled")

# 尝试不同的导入路径
try:
    from useit_ai_run.llm_utils.llm_utils import gbk_encode_decode, is_image_path, encode_image
except ModuleNotFoundError:
    try:
        from .llm_utils import gbk_encode_decode, is_image_path, encode_image
    except ImportError:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent))
        from llm_utils import gbk_encode_decode, is_image_path, encode_image



def _is_base64_image(text: str) -> bool:
    """Check if text is a base64 encoded image."""
    if not isinstance(text, str) or len(text) < 100:
        return False
    # Check if it looks like base64 (alphanumeric + / + = at end)
    # and is long enough to be an image
    return all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=' for c in text[:100])


def _prepare_messages(messages: list, system: str) -> list:

    final_messages = [
        {"role": "system", "content": [{"type": "text", "text": system}]}
    ]

    if isinstance(messages, str):
        final_messages.append({
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": gbk_encode_decode(messages)
                }]
            })
        return final_messages

    for item in messages:
        contents = []
        if isinstance(item, dict) and "content" in item:
            for cnt in item["content"]:
                if isinstance(cnt, str):
                    # Check if it's a file path to an image
                    if is_image_path(cnt):
                        base64_image = encode_image(cnt)
                        content = {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                            }
                    # Check if it's already base64 encoded image data
                    elif _is_base64_image(cnt):
                        content = {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{cnt}"}
                            }
                    else:
                        content = {
                            "type": "text",
                            "text": gbk_encode_decode(cnt)
                            }

                    contents.append(content)

            final_messages.append({"role": "user", "content": contents})

        elif isinstance(item, str):
            contents.append({"type": "text", "text": gbk_encode_decode(item)})
            final_messages.append({"role": "user", "content": contents})

    return final_messages


def _to_responses_input(final_messages: list) -> list:
    responses_input = []
    for msg in final_messages:
        role = msg.get("role", "user")
        contents = []
        for item in msg.get("content", []):
            if item.get("type") == "text":
                contents.append({"type": "input_text", "text": item.get("text", "")})
            elif item.get("type") == "image_url":
                image_url = (item.get("image_url") or {}).get("url")
                if image_url:
                    contents.append({"type": "input_image", "image_url": image_url})
        # Responses API expects a dict with role and content list
        responses_input.append({"role": role, "content": contents})
    return responses_input


def _process_responses_output(response):
    
    model = getattr(response, "model", None)
    outputs = getattr(response, "output", None)
    
    content = None # Initialize content to avoid UnboundLocalError
    if outputs and len(outputs) > 0:
        
        # skip thinking output
        for output in outputs:
            if hasattr(output, "type") and output.type in ["thinking", "reasoning"]:
                continue
            
            # get the first content
            content = output.content
        
        if content and len(content) > 0 and hasattr(content[0], "text"):
            text = content[0].text
    
    else:
        text = ""
        
    usage = getattr(response, "usage", None)
    total_tokens = 0
    if usage is not None:
        total_tokens = getattr(usage, "total_tokens", None)
        if total_tokens is None:
            total_tokens = int(getattr(usage, "input_tokens", 0) + getattr(usage, "output_tokens", 0))
    return text, model, total_tokens



def run_llm(messages: list,
            system: str,
            llm: str,
            max_tokens: int = 2048,
            temperature: float = 0,
            api_keys: dict | None = None,
            mode: str = "api",  # kept for compatibility, ignored except for equality check
            api_base: str | None = None,  # None for OpenAI API base
            tools: list | None = None  # Optional OpenAI Responses API tools param
            ):
    """
    Basic LLM caller using OpenAI-compatible Chat Completions HTTP API.
    
    Returns:
        tuple: (response_text, token_usage_dict) where token_usage_dict is {"model_name": token_count}
    """

    api_key = None
    if api_keys and "OPENAI_API_KEY" in api_keys:
        api_key = api_keys["OPENAI_API_KEY"]
    else:
        api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return "Error: api_keys with OPENAI_API_KEY is required.", {llm: 0}

    client_kwargs = {}
    if api_base:
        client_kwargs["base_url"] = api_base
    if api_key:
        client_kwargs["api_key"] = api_key
        
    # Create client
    client = OpenAI(**client_kwargs)

    final_messages = _prepare_messages(messages, system)
    responses_input = _to_responses_input(final_messages)
    
    # special handling for gpt-5
    if llm.startswith("gpt-5"):
        llm_kwargs = {
            "reasoning": { "effort": "none" },  # none = 关闭reasoning，最快
            "text": { "verbosity": "medium" },
        }   
    else:
        llm_kwargs = {}
    
    create_kwargs = dict(
        model=llm,
        input=responses_input,
        max_output_tokens=max_tokens,
        temperature=temperature if not llm.startswith("gpt-5") else None,
        **llm_kwargs,
    )

    # Optionally pass tools (e.g., {"type": "web_search"}, function calling, file_search, mcp)
    if tools:
        create_kwargs["tools"] = tools

    response = client.responses.create(**create_kwargs)
    print(f"Response: {response}")
    text, model, total_tokens = _process_responses_output(response)
    token_usage_dict = {model: total_tokens}
    return text, token_usage_dict


def run_llm_streaming(
    messages: list,
    system: str,
    llm: str,
    max_tokens: int = 2048,
    temperature: float = 0,
    api_keys: dict | None = None,
    streaming_callback: Optional[BaseCallbackHandler] = None
):
    """
    使用 LangChain ChatOpenAI 的流式调用

    Args:
        messages: 消息列表，格式为 [{"content": "..."}]
        system: 系统提示
        llm: 模型名称
        max_tokens: 最大 token 数
        temperature: 温度参数
        api_keys: API 密钥字典
        streaming_callback: LangChain BaseCallbackHandler 实例

    Returns:
        tuple: (response_text, token_usage_dict)
    """

    if not LANGCHAIN_AVAILABLE:
        print("Warning: LangChain not available, falling back to non-streaming run_llm")
        return run_llm(messages, system, llm, max_tokens, temperature, api_keys)

    # 获取 API key
    api_key = None
    if api_keys and "OPENAI_API_KEY" in api_keys:
        api_key = api_keys["OPENAI_API_KEY"]
    else:
        api_key = os.environ.get("OPENAI_API_KEY")

    if not api_key:
        return "Error: api_keys with OPENAI_API_KEY is required.", {llm: 0}

    # 创建 ChatOpenAI 实例
    llm_instance = ChatOpenAI(
        model=llm,
        temperature=temperature,
        max_tokens=max_tokens,
        streaming=True,  # 🔥 启用流式
        openai_api_key=api_key
    )

    # 构建 LangChain 消息
    langchain_messages = [SystemMessage(content=system)]

    # 处理用户消息（简化版，只处理文本）
    for msg in messages:
        if isinstance(msg, dict) and "content" in msg:
            content = msg["content"]
            if isinstance(content, list):
                # 只取第一个文本内容
                text_content = next((c for c in content if isinstance(c, str)), "")
                langchain_messages.append(HumanMessage(content=text_content))
            else:
                langchain_messages.append(HumanMessage(content=content))
        elif isinstance(msg, str):
            langchain_messages.append(HumanMessage(content=msg))

    # 配置 callbacks
    callbacks = [streaming_callback] if streaming_callback else []

    try:
        # 调用 LLM
        response = llm_instance.invoke(
            langchain_messages,
            config={"callbacks": callbacks}
        )

        # 提取 token 使用情况
        token_usage = response.response_metadata.get("token_usage", {})
        total_tokens = token_usage.get("total_tokens", 0)

        return response.content, {llm: total_tokens}

    except Exception as e:
        error_msg = f"LangChain LLM call failed: {str(e)}"
        print(error_msg)
        return error_msg, {llm: 0}



