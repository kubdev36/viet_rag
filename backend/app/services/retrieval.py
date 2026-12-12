"""Tìm kiếm chunk liên quan tới câu hỏi, trong một số bộ tài liệu hoặc tất cả.

Hiện chỉ tìm theo vector (cosine). Tuần 4: thêm BM25 có tách từ tiếng Việt (tìm kiếm lai). Tuần 5: rerank.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.llm import get_llm
from app.models import Chunk, Document, KnowledgeBase
from app.schemas.retrieval import SearchHit

_OVERFETCH = 3


def search(
    db: Session,
    query: str,
    top_k: int,
    *,
    kb_ids: Sequence[uuid.UUID] | None = None,
    min_score: float = 0.0,
) -> list[SearchHit]:
    """kb_ids = None: tìm trong mọi bộ tài liệu."""
    query_vector = get_llm().embed([query])[0]
    distance = Chunk.embedding.cosine_distance(query_vector)
    stmt = (
        select(Chunk, Document.filename, KnowledgeBase.name, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .join(KnowledgeBase, KnowledgeBase.id == Chunk.kb_id)
        .order_by(distance)
        # Lấy dư để còn đủ top_k sau khi bỏ chunk trùng nội dung.
        .limit(top_k * _OVERFETCH)
    )
    if kb_ids is not None:
        stmt = stmt.where(Chunk.kb_id.in_(kb_ids))
    if min_score > 0:
        stmt = stmt.where(distance <= 1 - min_score)  # score = 1 - distance
    hits: list[SearchHit] = []
    seen: set[str] = set()
    for chunk, filename, kb_name, dist in db.execute(stmt):
        # Cùng một tệp được tải vào nhiều bộ tài liệu sẽ cho các chunk giống hệt nhau;
        # giữ bản điểm cao nhất (đến trước) để không phí chỗ trong ngữ cảnh gửi cho LLM.
        key = " ".join(chunk.content.split())
        if key in seen:
            continue
        seen.add(key)
        hits.append(
            SearchHit(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                kb_id=chunk.kb_id,
                kb_name=kb_name,
                filename=filename,
                page=chunk.page,
                content=chunk.content,
                score=round(1 - float(dist), 4),
            )
        )
        if len(hits) == top_k:
            break
    return hits
