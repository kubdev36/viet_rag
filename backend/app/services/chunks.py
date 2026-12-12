"""Sửa chunk bằng tay: sửa nội dung, bật/tắt, thêm, xoá.

Sửa nội dung thì tính lại embedding và chỉ mục từ khóa cho đúng chunk đó (kèm tiêu đề ngữ cảnh như khi
nạp), không phải xử lý lại cả tài liệu. Embedding được tính trước khi ghi: gọi model lỗi thì chunk giữ
nguyên, không bao giờ có nội dung mới đi với vector cũ.
"""

from datetime import UTC, datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.llm import get_llm
from app.models import Chunk, Document
from app.rag import keywords
from app.rag.chunking import search_text

MAX_CHARS = 8000


class ChunkEditError(ValueError):
    """Yêu cầu sửa không hợp lệ (nội dung rỗng, quá dài, tài liệu đang xử lý)."""


class DocumentBusy(ChunkEditError):
    """Tài liệu đang được xử lý: chunk sắp bị thay toàn bộ, sửa lúc này sẽ mất."""


def _clean(content: str) -> str:
    content = content.strip()
    if not content:
        raise ChunkEditError("Nội dung chunk không được để trống")
    if len(content) > MAX_CHARS:
        raise ChunkEditError(f"Chunk dài tối đa {MAX_CHARS} ký tự")
    return content


def _check_editable(doc: Document) -> None:
    if doc.status != "done":
        raise DocumentBusy("Tài liệu đang chờ hoặc đang xử lý; hãy sửa sau khi xử lý xong")


def _index(content: str, meta: dict | None) -> dict:
    """Embedding và chỉ mục từ khóa của một chunk, tính trên nội dung kèm tiêu đề ngữ cảnh."""
    text = search_text(content, meta)
    return {
        "embedding": get_llm().embed([text])[0],
        **keywords.index_fields(text, settings.keyword_tokenizer),
    }


def update_chunk(
    db: Session, chunk: Chunk, *, content: str | None = None, enabled: bool | None = None
) -> Chunk:
    doc = db.get(Document, chunk.document_id)
    _check_editable(doc)
    if content is not None:
        content = _clean(content)
        if content != chunk.content:
            fields = _index(content, chunk.meta)  # gọi model trước khi đổi gì
            chunk.content = content
            chunk.embedding = fields["embedding"]
            chunk.search_tokens = fields["search_tokens"]
            chunk.n_tokens = fields["n_tokens"]
            chunk.edited_at = datetime.now(UTC)
    if enabled is not None:
        chunk.enabled = enabled
    db.commit()
    db.refresh(chunk)
    return chunk


def create_chunk(db: Session, doc: Document, content: str) -> Chunk:
    """Thêm chunk vào cuối tài liệu. Chunk thêm tay không có trang hay vị trí trong văn bản."""
    _check_editable(doc)
    content = _clean(content)
    fields = _index(content, None)
    last = db.scalar(select(func.max(Chunk.ord)).where(Chunk.document_id == doc.id))
    chunk = Chunk(
        document_id=doc.id,
        kb_id=doc.kb_id,
        ord=(last + 1) if last is not None else 0,
        content=content,
        edited_at=datetime.now(UTC),
        **fields,
    )
    db.add(chunk)
    db.execute(update(Document).where(Document.id == doc.id).values(n_chunks=Document.n_chunks + 1))
    db.commit()
    db.refresh(chunk)
    return chunk


def delete_chunk(db: Session, chunk: Chunk) -> None:
    doc = db.get(Document, chunk.document_id)
    _check_editable(doc)
    db.delete(chunk)
    db.execute(update(Document).where(Document.id == doc.id).values(n_chunks=Document.n_chunks - 1))
    db.commit()


def count_edited(db: Session, doc: Document) -> int:
    """Số chunk người dùng đã thay đổi (sửa, tự thêm hoặc tắt): mất hết nếu xử lý lại tài liệu."""
    return db.scalar(
        select(func.count()).where(
            Chunk.document_id == doc.id, or_(Chunk.edited_at.is_not(None), Chunk.enabled.is_(False))
        )
    )
