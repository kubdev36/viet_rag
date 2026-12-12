from fastapi import APIRouter

from app.api.deps import DbSession, KnowledgeBaseDep
from app.schemas.retrieval import ChatResponse, QueryRequest, SearchHit
from app.services import chat, retrieval

router = APIRouter(prefix="/knowledge-bases/{kb_id}", tags=["retrieval"])


@router.post("/search", response_model=list[SearchHit])
def search(kb: KnowledgeBaseDep, body: QueryRequest, db: DbSession) -> list[SearchHit]:
    return retrieval.search(db, kb.id, body.query, body.top_k, body.min_score)


@router.post("/chat", response_model=ChatResponse)
def ask(kb: KnowledgeBaseDep, body: QueryRequest, db: DbSession) -> ChatResponse:
    return chat.answer(db, kb.id, body.query, body.top_k)
