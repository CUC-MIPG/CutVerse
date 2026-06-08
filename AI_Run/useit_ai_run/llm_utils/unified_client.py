from __future__ import annotations

import logging
from typing import Any, AsyncGenerator, Dict, List, Optional, Union

from .base import BaseLLMClient, LLMResponse, StreamChunk, UnifiedMessage
from .message_builder import MessageBuilder
from .token_counter import global_token_tracker
from .adapters import get_adapter_import_error


def get_current_tracker():  # type: ignore[no-redef]
    return None


def _resolve_adapter(name: str):
    from . import adapters as adapter_pkg

    adapter = getattr(adapter_pkg, name, None)
    if adapter is not None:
        return adapter

    err = get_adapter_import_error(name)
    if err is not None:
        raise ImportError(f"{name} is unavailable: {err}")
    raise ImportError(f"{name} is unavailable")


MODEL_ADAPTERS = {
    "gpt-4o": "OpenAIAdapter",
    "gpt-4o-mini": "OpenAIAdapter",
    "gpt-4-turbo": "OpenAIAdapter",
    "gpt-4": "OpenAIAdapter",
    "gpt-3.5-turbo": "OpenAIAdapter",
    "gpt-5": "OpenAIResponsesAdapter",
    "gpt-5.1": "OpenAIResponsesAdapter",
    "gpt-5.2": "OpenAIResponsesAdapter",
    "o1": "OpenAIResponsesAdapter",
    "o1-preview": "OpenAIResponsesAdapter",
    "o1-mini": "OpenAIResponsesAdapter",
    "claude-3-5-sonnet": "ClaudeAdapter",
    "claude-3-5-haiku": "ClaudeAdapter",
    "claude-3-opus": "ClaudeAdapter",
    "claude": "ClaudeAdapter",
    "gemini-1.5-pro": "GeminiAdapter",
    "gemini-1.5-flash": "GeminiAdapter",
    "gemini-2.0-flash": "GeminiAdapter",
    "gemini-2.5-flash-preview": "GeminiAdapter",
    "gemini-3-flash-preview": "GeminiAdapter",
    "gemini": "GeminiAdapter",
    "llama": "vLLMAdapter",
    "mistral": "vLLMAdapter",
    "qwen": "vLLMAdapter",
}

PROVIDER_ADAPTERS = {
    "openai": "OpenAIAdapter",
    "gpt": "OpenAIAdapter",
    "responses": "OpenAIResponsesAdapter",
    "claude": "ClaudeAdapter",
    "anthropic": "ClaudeAdapter",
    "gemini": "GeminiAdapter",
    "google": "GeminiAdapter",
    "vllm": "vLLMAdapter",
    "local": "vLLMAdapter",
    "huggingface": "HuggingFaceAdapter",
}

ADAPTER_PROVIDER = {
    "OpenAIAdapter": "openai",
    "GPTAdapter": "openai",
    "OpenAIResponsesAdapter": "openai",
    "ClaudeAdapter": "anthropic",
    "AnthropicAdapter": "anthropic",
    "GeminiAdapter": "google",
    "GoogleAdapter": "google",
}


class UnifiedClient:
    def __init__(
        self,
        model: str = "gpt-4o-mini",
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        session_id: str = "default",
        **kwargs,
    ):
        self.model = model
        self.provider = provider
        self.session_id = session_id
        self.logger = logging.getLogger(__name__)
        self.adapter_class = self._select_adapter(model, provider)
        self.adapter = self.adapter_class(
            model=model,
            api_key=api_key,
            base_url=base_url,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )

    def _select_adapter(self, model: str, provider: Optional[str] = None) -> type:
        if provider:
            adapter_name = PROVIDER_ADAPTERS.get(provider.lower())
            if adapter_name:
                return _resolve_adapter(adapter_name)

        model_lower = model.lower()
        if model_lower.startswith("gpt-5") or model_lower.startswith("o1"):
            return _resolve_adapter("OpenAIResponsesAdapter")

        if model_lower in MODEL_ADAPTERS:
            return _resolve_adapter(MODEL_ADAPTERS[model_lower])

        for model_key, adapter_name in MODEL_ADAPTERS.items():
            if model_key in model_lower:
                return _resolve_adapter(adapter_name)

        for model_key, adapter_name in MODEL_ADAPTERS.items():
            keywords = [k for k in model_key.split("-") if k and k not in {"gpt"}]
            if any(keyword in model_lower for keyword in keywords):
                return _resolve_adapter(adapter_name)

        self.logger.warning(f"Unknown model {model}, falling back to OpenAI adapter")
        return _resolve_adapter("OpenAIAdapter")

    def _record_to_request_tracker(self, token_usage):
        tracker = get_current_tracker()
        if tracker and token_usage:
            provider = ADAPTER_PROVIDER.get(self.adapter_class.__name__, "unknown")
            tracker.record(
                input_tokens=token_usage.input_tokens,
                output_tokens=token_usage.output_tokens,
                total_tokens=token_usage.total_tokens,
                model=token_usage.model or self.model,
                provider=provider,
            )

    async def call(self, messages, system_prompt: str = "", **kwargs) -> LLMResponse:
        try:
            unified_messages = self._convert_messages(messages, system_prompt)
            response = await self.adapter.call(unified_messages, **kwargs)
            global_token_tracker.track_usage(
                session_id=self.session_id,
                token_usage=response.token_usage,
                operation="call",
            )
            self._record_to_request_tracker(response.token_usage)
            return response
        except Exception as e:
            self.logger.error(f"LLM call failed: {e}")
            return LLMResponse(content=f"Error: {str(e)}", model=self.model, finish_reason="error")

    async def stream(self, messages, system_prompt: str = "", **kwargs) -> AsyncGenerator[StreamChunk, None]:
        try:
            unified_messages = self._convert_messages(messages, system_prompt)
            async for chunk in self.adapter.stream(unified_messages, **kwargs):
                yield chunk
                if chunk.chunk_type == "complete":
                    token_usage = chunk.metadata.get("token_usage")
                    if token_usage:
                        global_token_tracker.track_usage(
                            session_id=self.session_id,
                            token_usage=token_usage,
                            operation="stream",
                        )
                        self._record_to_request_tracker(token_usage)
        except Exception as e:
            self.logger.error(f"LLM stream failed: {e}")
            yield StreamChunk(content=str(e), chunk_type="error", metadata={"error": str(e)})

    def _convert_messages(self, messages, system_prompt: str = "") -> List[UnifiedMessage]:
        if isinstance(messages, str):
            return MessageBuilder.from_simple_format(text=messages, system_prompt=system_prompt)
        if isinstance(messages, list):
            if not messages:
                return MessageBuilder.from_simple_format(system_prompt=system_prompt)
            first_item = messages[0]
            if isinstance(first_item, UnifiedMessage):
                if system_prompt:
                    system_msg = UnifiedMessage("system")
                    system_msg.add_text(system_prompt)
                    return [system_msg] + messages
                return messages
            if isinstance(first_item, dict) and "role" in first_item:
                return MessageBuilder.from_chat_format(messages, system_prompt)
            return MessageBuilder.from_interleave_list(messages, system_prompt)
        return MessageBuilder.from_simple_format(text=str(messages), system_prompt=system_prompt)

    def get_stats(self) -> Dict[str, Any]:
        adapter_stats = self.adapter.get_stats()
        session_stats = global_token_tracker.get_session_stats(self.session_id)
        return {
            "adapter": adapter_stats,
            "session": session_stats,
            "model": self.model,
            "provider": self.provider or "auto",
            "session_id": self.session_id,
        }

    def reset_stats(self):
        self.adapter.reset_stats()
        global_token_tracker.reset_session(self.session_id)

    async def call_with_tools(self, messages, tools, system_prompt: str = "", tool_choice: str = "auto", **kwargs) -> LLMResponse:
        return await self.call(messages, system_prompt=system_prompt, **kwargs)


async def call_llm(*args, **kwargs):
    client = UnifiedClient(*args, **kwargs)
    return await client.call(kwargs.get("messages", []))


async def stream_llm(*args, **kwargs):
    client = UnifiedClient(*args, **kwargs)
    async for chunk in client.stream(kwargs.get("messages", [])):
        yield chunk
