import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select, update

from app.api.deps import DbSession, DocumentDep, KnowledgeBaseDep
from app.llm import LLMUnavailable
from app.models import Chunk, Document
from app.rag.parsing import SUPPORTED_EXTENSIONS
from app.schemas.document import ChunkCreate, ChunkRead, ChunkUpdate, DocumentRead
from app.services import chunks, queue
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
    kb: KnowledgeBaseDep, db: DbSession, files: list[UploadFile] = File(...)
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
    # Tài liệu mới có status "queued": worker (app/worker.py) sẽ nhận và xử lý.
    db.commit()
    return docs


@router.post(
    "/documents/{doc_id}/reprocess", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED
)
def reprocess_document(doc: DocumentDep, db: DbSession, force: bool = False) -> Document:
    # Xử lý lại sẽ chia chunk từ đầu: chỉnh sửa tay bị mất, nên phải xác nhận (force=true).
    if not force and (n := chunks.count_edited(db, doc)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Tài liệu có {n} chunk đã sửa tay hoặc đã tắt; xử lý lại sẽ ghi đè các thay đổi này",
        )
    # Nếu một worker đang xử lý dở, locked_by bị xoá nên kết quả cũ của nó sẽ bị bỏ (fencing).
    db.execute(update(Document).where(Document.id == doc.id).values(**queue.enqueue_values()))
    db.commit()
    db.refresh(doc)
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


def _get_chunk(chunk_id: uuid.UUID, db: DbSession) -> Chunk:
    chunk = db.get(Chunk, chunk_id)
    if chunk is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy chunk")
    return chunk


def _edit_errors(e: Exception) -> HTTPException:
    if isinstance(e, chunks.DocumentBusy):
        return HTTPException(status.HTTP_409_CONFLICT, str(e))
    if isinstance(e, LLMUnavailable):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e))
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e))


@router.post("/documents/{doc_id}/chunks", response_model=ChunkRead, status_code=status.HTTP_201_CREATED)
def create_chunk(doc: DocumentDep, body: ChunkCreate, db: DbSession) -> Chunk:
    try:
        return chunks.create_chunk(db, doc, body.content)
    except (chunks.ChunkEditError, LLMUnavailable) as e:
        raise _edit_errors(e) from e


@router.patch("/chunks/{chunk_id}", response_model=ChunkRead)
def update_chunk(chunk_id: uuid.UUID, body: ChunkUpdate, db: DbSession) -> Chunk:
    chunk = _get_chunk(chunk_id, db)
    try:
        return chunks.update_chunk(db, chunk, content=body.content, enabled=body.enabled)
    except (chunks.ChunkEditError, LLMUnavailable) as e:
        raise _edit_errors(e) from e


@router.delete("/chunks/{chunk_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chunk(chunk_id: uuid.UUID, db: DbSession) -> None:
    try:
        chunks.delete_chunk(db, _get_chunk(chunk_id, db))
    except chunks.ChunkEditError as e:
        raise _edit_errors(e) from e
