import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.api.deps import DbSession, KnowledgeBaseDep
from app.models import KnowledgeBase
from app.schemas.retrieval import ChatResponse, MultiQueryRequest, QueryRequest, SearchHit
from app.services import chat, retrieval

router = APIRouter(tags=["retrieval"])


def _check_kb_ids(db: DbSession, kb_ids: list[uuid.UUID] | None) -> list[uuid.UUID] | None:
    if kb_ids is None:
        return None
    unique = list(dict.fromkeys(kb_ids))
    found = db.scalar(select(func.count()).select_from(KnowledgeBase).where(KnowledgeBase.id.in_(unique)))
    if found != len(unique):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Có bộ tài liệu không tồn tại")
    return unique


# Trên nhiều bộ tài liệu (hoặc tất cả, khi không truyền kb_ids)
@router.post("/search", response_model=list[SearchHit])
def search_many(body: MultiQueryRequest, db: DbSession) -> list[SearchHit]:
    kb_ids = _check_kb_ids(db, body.kb_ids)
    return retrieval.search(
        db,
        body.query,
        body.top_k,
        kb_ids=kb_ids,
        min_score=body.min_score,
        mode=body.mode,
        rerank=body.rerank,
        rewrite=body.rewrite,
    )


@router.post("/chat", response_model=ChatResponse)
def ask_many(body: MultiQueryRequest, db: DbSession) -> ChatResponse:
    return chat.answer(db, body.query, body.top_k, kb_ids=_check_kb_ids(db, body.kb_ids))


# Trên một bộ tài liệu
@router.post("/knowledge-bases/{kb_id}/search", response_model=list[SearchHit])
def search(kb: KnowledgeBaseDep, body: QueryRequest, db: DbSession) -> list[SearchHit]:
    return retrieval.search(
        db,
        body.query,
        body.top_k,
        kb_ids=[kb.id],
        min_score=body.min_score,
        mode=body.mode,
        rerank=body.rerank,
        rewrite=body.rewrite,
    )


@router.post("/knowledge-bases/{kb_id}/chat", response_model=ChatResponse)
def ask(kb: KnowledgeBaseDep, body: QueryRequest, db: DbSession) -> ChatResponse:
    return chat.answer(db, body.query, body.top_k, kb_ids=[kb.id])
