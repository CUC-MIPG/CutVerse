"""
Unified LLM utilities.
"""

from .unified_client import UnifiedClient, call_llm, stream_llm
from .message_builder import MessageBuilder, InterleaveListBuilder
from .token_counter import TokenCounter, TokenTracker, global_token_tracker
from .config import LLMConfig, ConfigManager, APIKeyManager, global_config_manager, global_api_key_manager
from .base import (
    BaseLLMClient,
    LangChainBasedClient,
    LLMResponse,
    StreamChunk,
    TokenUsage,
    UnifiedMessage,
    TextMessageContent,
    ImageMessageContent,
    interleave_to_messages,
)
from . import adapters as _adapters

_ADAPTER_EXPORTS = [
    "OpenAIAdapter",
    "GPTAdapter",
    "OpenAIResponsesAdapter",
    "ClaudeAdapter",
    "AnthropicAdapter",
    "GeminiAdapter",
    "GoogleAdapter",
    "vLLMAdapter",
    "LocalLLMAdapter",
    "HuggingFaceAdapter",
]

for _name in _ADAPTER_EXPORTS:
    if hasattr(_adapters, _name):
        globals()[_name] = getattr(_adapters, _name)

__version__ = "1.0.0"

__all__ = [
    "UnifiedClient",
    "call_llm",
    "stream_llm",
    "MessageBuilder",
    "InterleaveListBuilder",
    "UnifiedMessage",
    "TextMessageContent",
    "ImageMessageContent",
    "interleave_to_messages",
    "TokenCounter",
    "TokenTracker",
    "global_token_tracker",
    "TokenUsage",
    "LLMConfig",
    "ConfigManager",
    "APIKeyManager",
    "global_config_manager",
    "global_api_key_manager",
    "BaseLLMClient",
    "LangChainBasedClient",
    "LLMResponse",
    "StreamChunk",
]

__all__.extend([name for name in _ADAPTER_EXPORTS if name in globals()])
