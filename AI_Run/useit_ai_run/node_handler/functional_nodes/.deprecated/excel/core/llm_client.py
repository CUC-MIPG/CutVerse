"""
LLM客户端
统一的LLM调用接口（已迁移至使用统一LLM工具包）
"""

import os
import json
from typing import Dict, Optional, Tuple
import asyncio

# 使用统一LLM接口
from useit_ai_run.llm_utils import UnifiedClient
from useit_ai_run.llm_utils import call_llm as unified_call_llm

# 保持向后兼容
from openai import OpenAI


def load_api_keys(path: str = None) -> Dict[str, str]:
    """
    加载API密钥

    Args:
        path: 配置文件路径（默认为./config/api_keys.json）

    Returns:
        API密钥字典
    """
    if path is None:
        # 尝试多个可能的路径
        possible_paths = [
            './config/api_keys.json',
            '../config/api_keys.json',
            '../../config/api_keys.json',
        ]
        for p in possible_paths:
            if os.path.exists(p):
                path = p
                break

    if path is None or not os.path.exists(path):
        print("Warning: API keys file not found, using environment variables")
        return {
            'OPENAI_API_KEY': os.environ.get('OPENAI_API_KEY', '')
        }

    try:
        with open(path, 'r') as f:
            api_keys = json.load(f)

        # 设置环境变量
        if 'OPENAI_API_KEY' in api_keys:
            os.environ['OPENAI_API_KEY'] = api_keys['OPENAI_API_KEY']

        return api_keys
    except Exception as e:
        print(f"Failed to load API keys: {e}")
        return {}


def call_llm(
    prompt: str,
    system_prompt: str = "",
    model: str = "gpt-5.2",
    max_tokens: int = 4096,
    temperature: float = 0,
    api_key: Optional[str] = None
) -> Tuple[str, Dict[str, int]]:
    """
    调用LLM（使用统一接口，保持向后兼容）

    Args:
        prompt: 用户提示词
        system_prompt: 系统提示词
        model: 模型名称
        max_tokens: 最大token数
        temperature: 温度参数
        api_key: API密钥（可选，不提供则从环境变量读取）

    Returns:
        (响应文本, token使用量字典)
    """
    try:
        # 使用统一LLM接口
        async def _call():
            response = await unified_call_llm(
                messages=prompt,
                system_prompt=system_prompt,
                model=model,
                api_key=api_key,
                max_tokens=max_tokens,
                temperature=temperature
            )
            return response

        # 运行异步调用
        try:
            loop = asyncio.get_event_loop()
            response = loop.run_until_complete(_call())
        except RuntimeError:
            # 如果没有事件循环，创建一个新的
            response = asyncio.run(_call())

        return response.content, {model: response.token_usage.total_tokens}

    except Exception as e:
        # 回退到原始实现
        return _call_llm_legacy(prompt, system_prompt, model, max_tokens, temperature, api_key)


def _call_llm_legacy(
    prompt: str,
    system_prompt: str = "",
    model: str = "gpt-5.2",
    max_tokens: int = 4096,
    temperature: float = 0,
    api_key: Optional[str] = None
) -> Tuple[str, Dict[str, int]]:
    """
    原始LLM调用实现（作为回退）
    """
    if api_key is None:
        api_key = os.environ.get("OPENAI_API_KEY")

    if not api_key:
        return "Error: OPENAI_API_KEY not found", {model: 0}

    try:
        client = OpenAI(api_key=api_key)

        # 准备消息
        messages = []
        if system_prompt:
            messages.append({
                "role": "system",
                "content": [{"type": "text", "text": system_prompt}]
            })

        messages.append({
            "role": "user",
            "content": [{"type": "text", "text": prompt}]
        })

        # 特殊处理gpt-5
        if model.startswith("gpt-5"):
            create_kwargs = {
                "model": model,
                "input": messages,
                "max_output_tokens": max_tokens,
                "reasoning": {"effort": "none"},  # none = 关闭reasoning，最快
                "text": {"verbosity": "medium"},
            }
        else:
            create_kwargs = {
                "model": model,
                "input": messages,
                "max_output_tokens": max_tokens,
                "temperature": temperature,
            }

        response = client.responses.create(**create_kwargs)

        # 提取响应文本
        text = ""
        if response.output and len(response.output) > 0:
            for output in response.output:
                if hasattr(output, "type") and output.type in ["thinking", "reasoning"]:
                    continue
                if output.content and len(output.content) > 0:
                    text = output.content[0].text
                    break

        # 提取token使用量
        total_tokens = 0
        if response.usage:
            total_tokens = getattr(response.usage, "total_tokens", None)
            if total_tokens is None:
                total_tokens = (
                    getattr(response.usage, "input_tokens", 0) +
                    getattr(response.usage, "output_tokens", 0)
                )

        return text, {response.model: total_tokens}

    except Exception as e:
        return f"Error calling LLM: {str(e)}", {model: 0}
