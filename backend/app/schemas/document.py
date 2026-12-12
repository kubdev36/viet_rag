import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.document import DocumentStatus


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kb_id: uuid.UUID
    filename: str
    status: DocumentStatus
    error: str | None
    n_chunks: int
    created_at: datetime
    attempts: int
    progress_done: int
    progress_total: int


class ChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ord: int
    page: int | None
    content: str
    # Với văn bản pháp luật: "Điều 120, Khoản 2–3" và tiêu đề ngữ cảnh "Luật … › Chương … › Điều …".
    location: str | None = None
    heading: str | None = None
    # Chunk bị tắt không xuất hiện trong tìm kiếm và hỏi đáp.
    enabled: bool = True
    # Thời điểm người dùng sửa hoặc tự thêm chunk; None nếu do hệ thống tạo.
    edited_at: datetime | None = None


class ChunkUpdate(BaseModel):
    content: str | None = Field(default=None, max_length=20000)
    enabled: bool | None = None

    @model_validator(mode="after")
    def _not_empty(self) -> "ChunkUpdate":
        if self.content is None and self.enabled is None:
            raise ValueError("Cần ít nhất một trong hai trường: content, enabled")
        return self


class ChunkCreate(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
