from typing import Protocol, TypedDict


class Message(TypedDict):
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMUnavailable(RuntimeError):
    """Không gọi được model (server chưa chạy hoặc chưa có model)."""


class LLMProvider(Protocol):
    """Giao diện chung. Thêm Claude ở giai đoạn sau chỉ cần một lớp mới theo giao diện này."""

    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def chat(self, messages: list[Message], *, max_tokens: int | None = None) -> str: ...
