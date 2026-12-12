import uuid
from typing import Literal

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    # Bỏ các đoạn có độ tương đồng thấp hơn ngưỡng này (0 = không lọc).
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    # Cách tìm; bỏ trống = theo cấu hình máy chủ (mặc định "hybrid").
    mode: Literal["vector", "keyword", "hybrid"] | None = None
    # Chấm lại ứng viên bằng cross-encoder; bỏ trống = bật nếu máy chủ có cấu hình RERANK_URL.
    rerank: bool | None = None
    # Viết lại câu hỏi bằng thuật ngữ pháp lý trước khi tìm (thử nghiệm); bỏ trống = theo cấu hình.
    rewrite: bool | None = None


class MultiQueryRequest(QueryRequest):
    # Bộ tài liệu cần tìm; bỏ trống (null) = tất cả.
    kb_ids: list[uuid.UUID] | None = Field(default=None, min_length=1, max_length=100)


class SearchHit(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    kb_id: uuid.UUID
    kb_name: str
    filename: str
    page: int | None
    content: str
    # Độ tương đồng cosine với câu hỏi (0–1), có ở mọi chế độ tìm để ngưỡng min_score luôn cùng nghĩa.
    score: float
    # Điểm BM25 (không giới hạn trên); None khi chunk không chứa từ nào của câu hỏi hoặc chế độ "vector".
    keyword_score: float | None = None
    # Điểm của cross-encoder (0–1); None khi không rerank. Khi có, kết quả được xếp theo điểm này.
    rerank_score: float | None = None
    # Vị trí trong văn bản pháp luật, ví dụ "Điều 120, Khoản 2–3"; None với tài liệu thường.
    location: str | None = None
    heading: str | None = None


class ChatSource(SearchHit):
    n: int
    cited: bool


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]
