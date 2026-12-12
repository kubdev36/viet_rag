import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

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
