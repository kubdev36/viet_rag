"""Model ORM. Import ở đây để Alembic và SQLAlchemy thấy đủ các bảng."""

from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus
from app.models.knowledge_base import KnowledgeBase

__all__ = ["Chunk", "Document", "DocumentStatus", "KnowledgeBase"]
