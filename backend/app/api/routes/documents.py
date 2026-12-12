from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select

from app.api.deps import DbSession, DocumentDep, KnowledgeBaseDep
from app.models import Chunk, Document, DocumentStatus
from app.rag.parsing import SUPPORTED_EXTENSIONS
from app.schemas.document import ChunkRead, DocumentRead
from app.services import ingestion
from app.storage import get_storage, object_key

router = APIRouter(tags=["documents"])

_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@router.get("/knowledge-bases/{kb_id}/documents", response_model=list[DocumentRead])
def list_documents(kb: KnowledgeBaseDep, db: DbSession) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.kb_id == kb.id).order_by(Document.created_at)))


@router.post(
    "/knowledge-bases/{kb_id}/documents",
    response_model=list[DocumentRead],
    status_code=status.HTTP_202_ACCEPTED,
)
def upload_documents(
    kb: KnowledgeBaseDep, db: DbSession, background: BackgroundTasks, files: list[UploadFile] = File(...)
) -> list[Document]:
    names = [Path(f.filename or "").name for f in files]
    unsupported = [n for n in names if Path(n).suffix.lower() not in SUPPORTED_EXTENSIONS]
    if unsupported:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Chưa hỗ trợ: {', '.join(unsupported)}. Hỗ trợ: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    storage = get_storage()
    docs = []
    for upload, name in zip(files, names, strict=True):
        doc = Document(kb_id=kb.id, filename=name)
        db.add(doc)
        db.flush()  # cần id trước khi lưu file
        storage.save(object_key(doc), upload.file.read())
        docs.append(doc)
    db.commit()
    for doc in docs:
        background.add_task(ingestion.process_document, doc.id)
    return docs


@router.post(
    "/documents/{doc_id}/reprocess", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED
)
def reprocess_document(doc: DocumentDep, db: DbSession, background: BackgroundTasks) -> Document:
    doc.status = DocumentStatus.QUEUED
    doc.error = None
    db.commit()
    background.add_task(ingestion.process_document, doc.id)
    return doc


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc: DocumentDep, db: DbSession) -> None:
    get_storage().delete(object_key(doc))
    db.delete(doc)
    db.commit()


@router.get("/documents/{doc_id}/file", response_class=Response)
def download_document(doc: DocumentDep) -> Response:
    """File gốc, hiển thị ngay trong trình duyệt nếu được (PDF, văn bản) để xem trước."""
    media_type = _MEDIA_TYPES.get(Path(doc.filename).suffix.lower(), "application/octet-stream")
    return Response(
        content=get_storage().load(object_key(doc)),
        media_type=media_type,
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(doc.filename)}"},
    )


@router.get("/documents/{doc_id}/chunks", response_model=list[ChunkRead])
def list_chunks(doc: DocumentDep, db: DbSession) -> list[Chunk]:
    return list(db.scalars(select(Chunk).where(Chunk.document_id == doc.id).order_by(Chunk.ord)))
