"""Lớp trừu tượng cho LLM. Phần còn lại của ứng dụng chỉ gọi get_llm(), không phụ thuộc nhà cung cấp."""

from functools import lru_cache

from app.core.config import settings
from app.llm.base import LLMProvider, LLMUnavailable, Message
from app.llm.ollama import OllamaProvider

__all__ = ["LLMProvider", "LLMUnavailable", "Message", "get_llm"]


@lru_cache
def get_llm() -> LLMProvider:
    return OllamaProvider(settings)
