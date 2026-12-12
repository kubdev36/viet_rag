"""Tìm kiếm chunk liên quan tới câu hỏi.

Hiện chỉ tìm theo vector (cosine). Tuần 4: thêm BM25 có tách từ tiếng Việt (tìm kiếm lai). Tuần 5: rerank.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm import get_llm
from app.models import Chunk, Document
from app.schemas.retrieval import SearchHit


def search(db: Session, kb_id: uuid.UUID, query: str, top_k: int, min_score: float = 0.0) -> list[SearchHit]:
    query_vector = get_llm().embed([query])[0]
    distance = Chunk.embedding.cosine_distance(query_vector)
    stmt = (
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.kb_id == kb_id)
        .order_by(distance)
        .limit(top_k)
    )
    if min_score > 0:
        stmt = stmt.where(distance <= 1 - min_score)  # score = 1 - distance
    rows = db.execute(stmt).all()
    return [
        SearchHit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            page=chunk.page,
            content=chunk.content,
            score=round(1 - float(dist), 4),
        )
        for chunk, filename, dist in rows
    ]
