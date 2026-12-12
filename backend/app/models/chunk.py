import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, Text, text, true
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import settings
from app.db.base import Base


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    kb_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("knowledge_bases.id", ondelete="CASCADE"), index=True)
    ord: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(Vector(settings.embed_dim))
    # Từ khóa đã tách (app/rag/keywords.py) kèm vị trí, cho tìm kiếm BM25; n_tokens là độ dài chunk tính
    # theo từ. NULL với chunk chưa được lập chỉ mục từ khóa: chunk đó chỉ tìm được bằng vector.
    search_tokens: Mapped[str | None] = mapped_column(TSVECTOR)
    n_tokens: Mapped[int | None] = mapped_column(Integer)
    # Vị trí trong văn bản có cấu trúc (app/rag/legal.py): law, chapter, article, clauses, location,
    # heading. NULL với tài liệu chia theo cách chung.
    meta: Mapped[dict | None] = mapped_column(JSONB)
    # Chunk bị tắt vẫn được giữ (bật lại được) nhưng không xuất hiện trong tìm kiếm và hỏi đáp.
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Lần cuối người dùng sửa nội dung hoặc tự thêm chunk; NULL nếu chunk do hệ thống tạo và chưa sửa.
    # Xử lý lại tài liệu sẽ chia chunk từ đầu và ghi đè các chỉnh sửa này.
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def location(self) -> str | None:
        return (self.meta or {}).get("location")

    @property
    def heading(self) -> str | None:
        return (self.meta or {}).get("heading")

    __table_args__ = (
        Index("ix_chunks_search_tokens", "search_tokens", postgresql_using="gin"),
        # Tìm nhanh các chunk của một Điều khi câu hỏi nêu số điều.
        Index("ix_chunks_article", "kb_id", text("(meta ->> 'article')")),
    )
