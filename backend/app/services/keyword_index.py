"""Lập lại chỉ mục từ khóa (BM25) cho các chunk đã có, không cần tính lại embedding."""

import logging

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Chunk
from app.rag import keywords
from app.rag.chunking import search_text

log = logging.getLogger(__name__)


def reindex(db: Session, *, only_missing: bool = False, batch_size: int = 200) -> int:
    """Trả về số chunk đã lập chỉ mục. only_missing: chỉ xử lý chunk chưa có chỉ mục."""
    mode = settings.keyword_tokenizer
    done = 0
    last_id = None
    while True:
        stmt = select(Chunk.id, Chunk.content, Chunk.meta).order_by(Chunk.id).limit(batch_size)
        if last_id is not None:
            stmt = stmt.where(Chunk.id > last_id)
        if only_missing:
            stmt = stmt.where(Chunk.search_tokens.is_(None))
        rows = db.execute(stmt).all()
        if not rows:
            break
        for chunk_id, content, meta in rows:
            fields = keywords.index_fields(search_text(content, meta), mode)
            db.execute(update(Chunk).where(Chunk.id == chunk_id).values(**fields))
        db.commit()
        done += len(rows)
        last_id = rows[-1][0]
        log.info("Đã lập chỉ mục từ khóa %d chunk", done)
    return done
