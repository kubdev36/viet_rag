"""Hàng đợi xử lý tài liệu nằm ngay trong PostgreSQL.

Mỗi dòng của bảng documents có status 'queued' là một việc. Worker lấy việc bằng
SELECT ... FOR UPDATE SKIP LOCKED, nên nhiều worker chạy song song không bao giờ lấy trùng
và cũng không phải chờ nhau. Không cần Redis hay message broker.

Chịu lỗi:
- Worker ghi `locked_at` mỗi lần báo tiến độ (heartbeat). Worker chết thì heartbeat dừng;
  sau `lease_seconds`, `requeue_stale` trả việc lại hàng đợi.
- Mọi lần ghi của worker đều kèm điều kiện `locked_by = worker_id` (fencing): một worker
  tưởng đã chết nhưng sống lại sẽ không ghi đè được việc đã giao cho worker khác.
"""

import logging
import threading
import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from sqlalchemy import CursorResult, and_, case, func, select, update
from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus
from app.models.document import IN_PROGRESS

log = logging.getLogger(__name__)


def load_fresh(db: Session, doc_id: uuid.UUID) -> Document | None:
    """Đọc lại tài liệu từ database, bỏ qua bản cũ còn trong session (worker khác có thể vừa sửa)."""
    return db.scalar(select(Document).where(Document.id == doc_id).execution_options(populate_existing=True))


def enqueue_values() -> dict[str, Any]:
    """Giá trị đưa một tài liệu về trạng thái chờ xử lý từ đầu."""
    return {
        "status": DocumentStatus.QUEUED,
        "error": None,
        "attempts": 0,
        "run_after": func.now(),
        "locked_by": None,
        "locked_at": None,
        "progress_done": 0,
        "progress_total": 0,
    }


def claim_next(db: Session, worker_id: str) -> uuid.UUID | None:
    """Nhận việc chờ lâu nhất đã đến hạn chạy. Trả về None nếu hàng đợi trống."""
    next_id = (
        select(Document.id)
        .where(Document.status == DocumentStatus.QUEUED, Document.run_after <= func.now())
        .order_by(Document.run_after, Document.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    doc_id = db.scalar(
        update(Document)
        .where(Document.id == next_id)
        .values(
            status=DocumentStatus.PARSING,
            attempts=Document.attempts + 1,
            locked_by=worker_id,
            locked_at=func.now(),
            progress_done=0,
            progress_total=0,
        )
        .returning(Document.id)
    )
    db.commit()
    return doc_id


def update_owned(db: Session, doc_id: uuid.UUID, worker_id: str, **values: Any) -> bool:
    """Cập nhật việc mình đang giữ, kèm heartbeat. False nếu việc đã bị xoá hoặc giao cho worker khác."""
    result: CursorResult = db.execute(  # type: ignore[assignment]
        update(Document)
        .where(Document.id == doc_id, Document.locked_by == worker_id)
        .values({"locked_at": func.now(), **values})
    )
    return result.rowcount == 1


def fail(
    db: Session,
    doc_id: uuid.UUID,
    worker_id: str,
    message: str,
    *,
    retry: bool,
    max_attempts: int,
    retry_base_seconds: int,
) -> None:
    """Ghi nhận lỗi: hẹn thử lại nếu còn lượt, nếu không thì đánh dấu lỗi hẳn."""
    doc = load_fresh(db, doc_id)
    if doc is None or doc.locked_by != worker_id:
        return
    if retry and doc.attempts < max_attempts:
        delay = timedelta(seconds=retry_base_seconds * 2 ** (doc.attempts - 1))
        update_owned(
            db,
            doc_id,
            worker_id,
            status=DocumentStatus.QUEUED,
            error=f"Lần thử {doc.attempts}/{max_attempts} lỗi: {message}",
            run_after=func.now() + delay,
            locked_by=None,
        )
    else:
        update_owned(db, doc_id, worker_id, status=DocumentStatus.ERROR, error=message, locked_by=None)
    db.commit()


def release(db: Session, doc_id: uuid.UUID, worker_id: str) -> None:
    """Trả việc về hàng đợi khi worker tắt giữa chừng; lần thử này không bị tính."""
    update_owned(
        db,
        doc_id,
        worker_id,
        status=DocumentStatus.QUEUED,
        attempts=Document.attempts - 1,
        run_after=func.now(),
        locked_by=None,
        locked_at=None,
    )
    db.commit()


def requeue_stale(db: Session, lease_seconds: int, max_attempts: int) -> int:
    """Thu hồi việc của worker đã chết (quá hạn thuê). Trả về số việc thu hồi được."""
    stale = and_(
        Document.status.in_(IN_PROGRESS),
        Document.locked_at < func.now() - timedelta(seconds=lease_seconds),
    )
    out_of_attempts = Document.attempts >= max_attempts
    result: CursorResult = db.execute(  # type: ignore[assignment]
        update(Document)
        .where(stale)
        .values(
            status=case((out_of_attempts, DocumentStatus.ERROR), else_=DocumentStatus.QUEUED),
            error=case(
                (out_of_attempts, "Worker dừng đột ngột quá nhiều lần khi xử lý tài liệu này."),
                else_=Document.error,
            ),
            run_after=func.now(),
            locked_by=None,
            locked_at=None,
        )
    )
    db.commit()
    return result.rowcount


class Heartbeat:
    """Luồng nền gia hạn hợp đồng thuê việc đều đặn, độc lập với thời gian của từng lô embedding.

    Nhờ vậy thời hạn thuê có thể ngắn (phát hiện worker chết nhanh) mà một lô embedding chạy
    CPU lâu vẫn không bị coi là chết. Dùng connection riêng, kèm điều kiện locked_by như mọi lần ghi.
    """

    def __init__(
        self,
        session_factory: Callable[[], Session],
        doc_id: uuid.UUID,
        worker_id: str,
        interval_seconds: float,
    ) -> None:
        self._session_factory = session_factory
        self._doc_id = doc_id
        self._worker_id = worker_id
        self._interval = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=f"heartbeat-{doc_id}", daemon=True)

    def __enter__(self) -> "Heartbeat":
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        self._stop.set()
        self._thread.join()

    def _run(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                with self._session_factory() as db:
                    db.execute(
                        update(Document)
                        .where(
                            Document.id == self._doc_id,
                            Document.locked_by == self._worker_id,
                            Document.status.in_(IN_PROGRESS),
                        )
                        .values(locked_at=func.now())
                    )
                    db.commit()
            except Exception:  # mất kết nối tạm thời: lần sau thử lại, hết hạn thì việc bị thu hồi
                log.warning("Heartbeat cho %s thất bại", self._doc_id, exc_info=True)
