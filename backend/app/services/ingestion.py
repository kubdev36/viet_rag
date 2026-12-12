"""Nạp một tài liệu: parse -> chunk -> embedding -> lưu. Do worker gọi (app/worker.py).

Lỗi ở bước đọc tệp (tệp hỏng, không có chữ) là lỗi vĩnh viễn: thử lại cũng vô ích.
Lỗi ở bước embedding/lưu (Ollama tắt, mất kết nối) là lỗi tạm thời: được hẹn thử lại.
"""

import logging
import uuid
from collections.abc import Callable

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.models import Chunk, DocumentStatus
from app.rag import keywords, legal
from app.rag.chunking import chunk_blocks
from app.rag.parsing import parse
from app.services import queue
from app.storage import object_key
from app.storage.base import Storage

log = logging.getLogger(__name__)


class LostOwnership(Exception):
    """Tài liệu đã bị xoá, hoặc việc đã bị thu hồi và giao cho worker khác."""


class Interrupted(Exception):
    """Worker đang tắt."""


def process_document(
    db: Session,
    doc_id: uuid.UUID,
    worker_id: str,
    *,
    llm: LLMProvider,
    storage: Storage,
    settings: Settings,
    should_stop: Callable[[], bool] = lambda: False,
) -> None:
    doc = queue.load_fresh(db, doc_id)
    if doc is None or doc.locked_by != worker_id:
        return
    fail_args = {
        "max_attempts": settings.worker_max_attempts,
        "retry_base_seconds": settings.worker_retry_base_seconds,
    }

    def checkpoint(**values: object) -> None:
        if should_stop():
            raise Interrupted
        if not queue.update_owned(db, doc_id, worker_id, **values):
            raise LostOwnership
        db.commit()

    # Bước 1: đọc và chia chunk. Lỗi ở đây không thử lại.
    try:
        blocks = parse(storage.load(object_key(doc)), doc.filename)
        if legal.is_legal(blocks):
            # Văn bản pháp luật: chia theo Điều/Khoản, kèm tiêu đề ngữ cảnh và vị trí.
            chunks = legal.chunk_legal(blocks, doc.filename, settings.chunk_max_chars)
        else:
            chunks = chunk_blocks(blocks, settings.chunk_max_chars, settings.chunk_overlap_chars)
        if not chunks:
            raise ValueError(
                "Không trích xuất được chữ nào. Có thể đây là PDF scan; OCR sẽ có ở giai đoạn sau."
            )
    except Exception as e:
        log.warning("Không đọc được %s: %s", doc.filename, e)
        db.rollback()
        queue.fail(db, doc_id, worker_id, f"Không đọc được tệp: {e}", retry=False, **fail_args)
        return

    # Bước 2: embedding theo lô, báo tiến độ sau mỗi lô. Lỗi ở đây được thử lại.
    try:
        checkpoint(status=DocumentStatus.EMBEDDING, progress_done=0, progress_total=len(chunks))
        vectors: list[list[float]] = []
        for start in range(0, len(chunks), settings.embed_batch_size):
            batch = chunks[start : start + settings.embed_batch_size]
            vectors.extend(llm.embed([c.search_text for c in batch]))
            checkpoint(progress_done=len(vectors))

        # Bước 3: thay chunk cũ bằng chunk mới và đánh dấu xong, trong cùng một transaction.
        db.execute(delete(Chunk).where(Chunk.document_id == doc_id))
        db.execute(
            insert(Chunk),
            [
                {
                    "document_id": doc_id,
                    "kb_id": doc.kb_id,
                    "ord": i,
                    "content": c.text,
                    "page": c.page,
                    "embedding": v,
                    "meta": c.meta,
                    **keywords.index_fields(c.search_text, settings.keyword_tokenizer),
                }
                for i, (c, v) in enumerate(zip(chunks, vectors, strict=True))
            ],
        )
        if not queue.update_owned(
            db,
            doc_id,
            worker_id,
            status=DocumentStatus.DONE,
            error=None,
            n_chunks=len(chunks),
            locked_by=None,
            locked_at=None,
        ):
            raise LostOwnership
        db.commit()
        log.info("Đã nạp %s: %d chunk", doc.filename, len(chunks))
    except Interrupted:
        db.rollback()
        queue.release(db, doc_id, worker_id)
        log.info("Đang tắt: trả %s về hàng đợi", doc.filename)
        raise
    except LostOwnership:
        db.rollback()
        log.warning("Bỏ việc %s: tài liệu đã bị xoá hoặc đã giao cho worker khác", doc_id)
    except Exception as e:
        db.rollback()
        log.exception("Nạp %s thất bại", doc.filename)
        queue.fail(db, doc_id, worker_id, str(e) or type(e).__name__, retry=True, **fail_args)
