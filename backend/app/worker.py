"""Worker xử lý tài liệu. Chạy: python -m app.worker

Có thể chạy nhiều bản song song (docker compose up --scale worker=2): hàng đợi dùng
SKIP LOCKED nên mỗi tài liệu chỉ được một worker nhận.
"""

import logging
import os
import signal
import socket
import threading
import time

from sqlalchemy.exc import OperationalError, ProgrammingError

from app.core.config import settings
from app.core.logging import setup_logging
from app.db.session import SessionLocal
from app.llm import get_llm
from app.services import queue
from app.services.ingestion import Interrupted, process_document
from app.storage import get_storage

log = logging.getLogger("app.worker")

# Thu hồi việc của worker chết không cần chạy mỗi vòng lặp.
REAP_INTERVAL_SECONDS = 30


def main() -> None:
    setup_logging()
    worker_id = f"{socket.gethostname()}-{os.getpid()}"
    stop = threading.Event()

    def on_signal(signum: int, _frame: object) -> None:
        log.info("Nhận tín hiệu %s, dừng sau khi trả việc đang làm", signal.Signals(signum).name)
        stop.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    storage = get_storage()
    storage.ensure_ready()
    llm = get_llm()
    log.info("Worker %s bắt đầu", worker_id)

    last_reap = 0.0
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                if time.monotonic() - last_reap > REAP_INTERVAL_SECONDS:
                    n = queue.requeue_stale(db, settings.worker_lease_seconds, settings.worker_max_attempts)
                    if n:
                        log.warning("Thu hồi %d việc của worker đã dừng", n)
                    last_reap = time.monotonic()

                doc_id = queue.claim_next(db, worker_id)
                if doc_id is None:
                    stop.wait(settings.worker_poll_seconds)
                    continue
                with queue.Heartbeat(SessionLocal, doc_id, worker_id, settings.worker_lease_seconds / 4):
                    process_document(
                        db,
                        doc_id,
                        worker_id,
                        llm=llm,
                        storage=storage,
                        settings=settings,
                        should_stop=stop.is_set,
                    )
        except Interrupted:
            break
        except (OperationalError, ProgrammingError) as e:
            # Database chưa sẵn sàng hoặc chưa chạy migration: chờ rồi thử lại.
            log.warning("Chưa kết nối được database: %s", e.__class__.__name__)
            stop.wait(5)
    log.info("Worker %s đã dừng", worker_id)


if __name__ == "__main__":
    main()
