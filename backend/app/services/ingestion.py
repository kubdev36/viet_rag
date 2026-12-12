"""Nạp tài liệu: parse -> chunk -> embedding -> lưu.

Hiện chạy bằng BackgroundTasks của FastAPI (mất việc nếu server tắt giữa chừng).
Tuần 2 sẽ thay bằng hàng đợi trong PostgreSQL để chạy tiếp được.
"""

import logging
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.llm import get_llm
from app.models import Chunk, Document, DocumentStatus
from app.rag.chunking import chunk_blocks
from app.rag.parsing import parse
from app.storage import get_storage, object_key

log = logging.getLogger(__name__)


def _set_status(db: Session, doc: Document, status: DocumentStatus) -> None:
    doc.status = status
    db.commit()


def process_document(doc_id: uuid.UUID) -> None:
    with SessionLocal() as db:
        doc = db.get(Document, doc_id)
        if doc is None:  # đã bị xoá trước khi kịp xử lý
            return
        try:
            _set_status(db, doc, DocumentStatus.PARSING)
            data = get_storage().load(object_key(doc))
            chunks = chunk_blocks(
                parse(data, doc.filename), settings.chunk_max_chars, settings.chunk_overlap_chars
            )
            if not chunks:
                raise ValueError(
                    "Không trích xuất được chữ nào. Có thể đây là PDF scan; OCR sẽ có ở giai đoạn sau."
                )

            _set_status(db, doc, DocumentStatus.EMBEDDING)
            llm = get_llm()
            vectors: list[list[float]] = []
            for start in range(0, len(chunks), settings.embed_batch_size):
                batch = chunks[start : start + settings.embed_batch_size]
                vectors.extend(llm.embed([c.text for c in batch]))

            db.execute(delete(Chunk).where(Chunk.document_id == doc.id))
            db.add_all(
                Chunk(document_id=doc.id, kb_id=doc.kb_id, ord=i, content=c.text, page=c.page, embedding=v)
                for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
            )
            doc.status = DocumentStatus.DONE
            doc.error = None
            doc.n_chunks = len(chunks)
            db.commit()
            log.info("Đã nạp %s: %d chunk", doc.filename, len(chunks))
        except Exception as e:  # ghi lỗi vào tài liệu để giao diện hiển thị
            log.exception("Nạp tài liệu %s thất bại", doc_id)
            db.rollback()
            doc.status = DocumentStatus.ERROR
            doc.error = str(e)
            db.commit()
