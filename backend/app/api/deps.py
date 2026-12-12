import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Document, KnowledgeBase

DbSession = Annotated[Session, Depends(get_db)]


def get_knowledge_base(kb_id: uuid.UUID, db: DbSession) -> KnowledgeBase:
    kb = db.get(KnowledgeBase, kb_id)
    if kb is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy bộ tài liệu")
    return kb


def get_document(doc_id: uuid.UUID, db: DbSession) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy tài liệu")
    return doc


KnowledgeBaseDep = Annotated[KnowledgeBase, Depends(get_knowledge_base)]
DocumentDep = Annotated[Document, Depends(get_document)]
