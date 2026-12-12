from fastapi import APIRouter, status
from sqlalchemy import func, select

from app.api.deps import DbSession, KnowledgeBaseDep
from app.models import Document, KnowledgeBase
from app.schemas.knowledge_base import KnowledgeBaseCreate, KnowledgeBaseRead, KnowledgeBaseUpdate
from app.storage import get_storage, object_key

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge-bases"])


def _count_documents(db: DbSession, kb: KnowledgeBase) -> int:
    return db.scalar(select(func.count()).select_from(Document).where(Document.kb_id == kb.id)) or 0


@router.get("", response_model=list[KnowledgeBaseRead])
def list_knowledge_bases(db: DbSession) -> list[KnowledgeBaseRead]:
    rows = db.execute(
        select(KnowledgeBase, func.count(Document.id))
        .outerjoin(Document, Document.kb_id == KnowledgeBase.id)
        .group_by(KnowledgeBase.id)
        .order_by(KnowledgeBase.created_at)
    ).all()
    return [KnowledgeBaseRead.model_validate(kb).model_copy(update={"n_documents": n}) for kb, n in rows]


@router.post("", response_model=KnowledgeBaseRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_base(body: KnowledgeBaseCreate, db: DbSession) -> KnowledgeBase:
    kb = KnowledgeBase(name=body.name.strip())
    db.add(kb)
    db.commit()
    db.refresh(kb)
    return kb


@router.get("/{kb_id}", response_model=KnowledgeBaseRead)
def get_knowledge_base(kb: KnowledgeBaseDep, db: DbSession) -> KnowledgeBaseRead:
    return KnowledgeBaseRead.model_validate(kb).model_copy(update={"n_documents": _count_documents(db, kb)})


@router.patch("/{kb_id}", response_model=KnowledgeBaseRead)
def update_knowledge_base(
    kb: KnowledgeBaseDep, body: KnowledgeBaseUpdate, db: DbSession
) -> KnowledgeBaseRead:
    kb.name = body.name.strip()
    db.commit()
    return KnowledgeBaseRead.model_validate(kb).model_copy(update={"n_documents": _count_documents(db, kb)})


@router.delete("/{kb_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_base(kb: KnowledgeBaseDep, db: DbSession) -> None:
    storage = get_storage()
    for doc in kb.documents:
        storage.delete(object_key(doc))
    db.delete(kb)
    db.commit()
