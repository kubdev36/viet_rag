import httpx

from app.core.config import Settings
from app.llm.base import LLMUnavailable, Message


class OllamaProvider:
    def __init__(self, settings: Settings) -> None:
        self._s = settings
        self._client = httpx.Client(
            base_url=settings.ollama_url,
            timeout=httpx.Timeout(settings.llm_timeout_seconds, connect=5.0),
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        payload: dict = {"model": self._s.embed_model, "input": texts, "keep_alive": self._s.keep_alive}
        if self._s.embed_on_cpu:
            # Không để model embedding chiếm GPU của LLM; nếu không hai model thay nhau nạp ở mỗi câu hỏi.
            payload["options"] = {"num_gpu": 0}
        return self._post("/api/embed", payload)["embeddings"]

    def chat(self, messages: list[Message], *, max_tokens: int | None = None) -> str:
        options: dict = {"num_ctx": self._s.num_ctx, "temperature": 0.2}
        if max_tokens is not None:
            options["num_predict"] = max_tokens
        payload = {
            "model": self._s.llm_model,
            "messages": messages,
            "stream": False,
            "keep_alive": self._s.keep_alive,
            "options": options,
        }
        return self._post("/api/chat", payload)["message"]["content"]

    def _post(self, path: str, payload: dict) -> dict:
        try:
            response = self._client.post(path, json=payload)
        except httpx.TransportError as e:
            raise LLMUnavailable(
                f"Không kết nối được Ollama tại {self._s.ollama_url}. Hãy chắc chắn Ollama đang chạy."
            ) from e
        if response.status_code == 404:
            model = payload["model"]
            raise LLMUnavailable(f"Ollama chưa có model '{model}'. Chạy: ollama pull {model}")
        response.raise_for_status()
        return response.json()
