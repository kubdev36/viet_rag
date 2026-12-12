"""Chấm lại mức liên quan giữa câu hỏi và từng đoạn bằng cross-encoder (mặc định bge-reranker-v2-m3).

Gọi API /v1/rerank (llama.cpp server; Jina và Cohere dùng cùng dạng), nên đổi nhà cung cấp chỉ cần đổi
RERANK_URL. Khác với embedding (so hai vector tính riêng), cross-encoder đọc câu hỏi và đoạn văn cùng lúc,
nên phân biệt tốt hơn "nói về cùng chủ đề" với "trả lời đúng câu hỏi", nhưng chậm hơn: chỉ dùng cho vài
chục ứng viên đã lọc trước.
"""

import math
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import settings


class RerankUnavailable(RuntimeError):
    """Không gọi được dịch vụ rerank."""


class Reranker(Protocol):
    def rerank(self, query: str, documents: list[str]) -> list[float]:
        """Điểm 0–1 cho từng đoạn, theo đúng thứ tự của documents."""
        ...


class HttpReranker:
    def __init__(self, url: str, model: str, timeout: float, scores_are_logits: bool) -> None:
        self._url = url
        self._model = model
        self._logits = scores_are_logits
        self._client = httpx.Client(base_url=url, timeout=httpx.Timeout(timeout, connect=5.0))

    def rerank(self, query: str, documents: list[str]) -> list[float]:
        if not documents:
            return []
        payload = {"model": self._model, "query": query, "documents": documents, "top_n": len(documents)}
        try:
            response = self._client.post("/v1/rerank", json=payload)
            response.raise_for_status()
        except httpx.HTTPError as e:
            raise RerankUnavailable(f"Không gọi được dịch vụ rerank tại {self._url}: {e}") from e
        scores = [0.0] * len(documents)
        for item in response.json()["results"]:
            score = float(item["relevance_score"])
            # llama.cpp trả logit thô của bge-reranker; đổi về 0–1 để ngưỡng dễ hiểu và ổn định.
            scores[item["index"]] = 1 / (1 + math.exp(-score)) if self._logits else score
        return scores


@lru_cache
def get_reranker() -> Reranker | None:
    """None khi chưa cấu hình RERANK_URL: tìm kiếm chạy như cũ, không rerank."""
    if not settings.rerank_url:
        return None
    return HttpReranker(
        settings.rerank_url,
        settings.rerank_model,
        settings.rerank_timeout_seconds,
        settings.rerank_scores_are_logits,
    )
