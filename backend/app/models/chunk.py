import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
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

    __table_args__ = (Index("ix_chunks_search_tokens", "search_tokens", postgresql_using="gin"),)
