import uuid

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    # Bỏ các đoạn có độ tương đồng thấp hơn ngưỡng này (0 = không lọc).
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)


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
    score: float


class ChatSource(SearchHit):
    n: int
    cited: bool


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]
