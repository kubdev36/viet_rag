"""Kiểm thử hàng đợi trên PostgreSQL thật (SKIP LOCKED không giả lập được).

Cần biến môi trường TEST_DATABASE_URL trỏ tới một database RIÊNG cho kiểm thử
(dữ liệu trong đó bị xoá sạch). Không có thì bỏ qua.
"""

import os
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.models import Chunk, Document, DocumentStatus, KnowledgeBase
from app.services import queue
from app.services.ingestion import Interrupted, process_document
from app.storage import object_key
from app.storage.local import LocalStorage

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL, reason="cần TEST_DATABASE_URL (PostgreSQL + pgvector)")

SETTINGS = Settings(embed_batch_size=2, worker_max_attempts=3, worker_retry_base_seconds=15)


class FakeLLM:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls = 0

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise ConnectionError("Ollama không phản hồi")
        return [[1.0] + [0.0] * (SETTINGS.embed_dim - 1) for _ in texts]

    def chat(self, messages):  # pragma: no cover - không dùng
        raise NotImplementedError


@pytest.fixture(scope="module")
def session_factory():
    engine = create_engine(TEST_DATABASE_URL)
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield sessionmaker(engine, expire_on_commit=False)
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db(session_factory):
    with session_factory() as session:
        yield session
        session.rollback()
        session.execute(text("TRUNCATE knowledge_bases, documents, chunks CASCADE"))
        session.commit()


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    s = LocalStorage(tmp_path)
    s.ensure_ready()
    return s


def make_docs(db: Session, storage: LocalStorage, n: int, content: str = "Một câu. " * 50) -> list[Document]:
    kb = KnowledgeBase(name="kb")
    db.add(kb)
    db.flush()
    docs = []
    for i in range(n):
        doc = Document(
            kb_id=kb.id, filename=f"doc{i}.txt", created_at=datetime.now(UTC) + timedelta(seconds=i)
        )
        db.add(doc)
        db.flush()
        storage.save(object_key(doc), content.encode())
        docs.append(doc)
    db.commit()
    return docs


def reload(db: Session, doc_id: uuid.UUID) -> Document:
    db.expire_all()
    return db.get(Document, doc_id)


def run(db, doc_id, worker, storage, llm=None, **kw):
    process_document(db, doc_id, worker, llm=llm or FakeLLM(), storage=storage, settings=SETTINGS, **kw)


def test_claim_takes_oldest_and_marks_owner(db, storage):
    first, second = make_docs(db, storage, 2)

    assert queue.claim_next(db, "w1") == first.id
    doc = reload(db, first.id)
    assert (doc.status, doc.locked_by, doc.attempts) == (DocumentStatus.PARSING, "w1", 1)

    assert queue.claim_next(db, "w2") == second.id
    assert queue.claim_next(db, "w3") is None


def test_claim_skips_rows_locked_by_another_transaction(db, storage, session_factory):
    first, second = make_docs(db, storage, 2)

    with session_factory() as other:
        # Một worker khác đang giữ khoá dòng đầu (chưa commit).
        other.execute(select(Document).where(Document.id == first.id).with_for_update())
        # Không phải chờ: SKIP LOCKED nhảy sang dòng kế tiếp.
        assert queue.claim_next(db, "w2") == second.id
        other.rollback()


def test_claim_respects_run_after(db, storage):
    [doc] = make_docs(db, storage, 1)
    db.execute(update(Document).values(run_after=datetime.now(UTC) + timedelta(minutes=5)))
    db.commit()
    assert queue.claim_next(db, "w1") is None


def test_process_stores_chunks_and_progress(db, storage):
    [doc] = make_docs(db, storage, 1, content="Câu số một rất dài. " * 300)
    queue.claim_next(db, "w1")
    run(db, doc.id, "w1", storage)

    doc = reload(db, doc.id)
    assert doc.status == DocumentStatus.DONE
    assert doc.locked_by is None
    assert doc.n_chunks > 2
    assert doc.progress_done == doc.progress_total == doc.n_chunks
    assert db.scalar(select(Chunk.id).where(Chunk.document_id == doc.id).limit(1)) is not None


def test_transient_error_is_retried_with_backoff(db, storage):
    [doc] = make_docs(db, storage, 1)
    queue.claim_next(db, "w1")
    run(db, doc.id, "w1", storage, llm=FakeLLM(fail_times=1))

    doc = reload(db, doc.id)
    assert doc.status == DocumentStatus.QUEUED
    assert "1/3" in doc.error
    assert doc.run_after > datetime.now(UTC) + timedelta(seconds=10)  # chờ khoảng 15 giây


def test_gives_up_after_max_attempts(db, storage):
    [doc] = make_docs(db, storage, 1)
    for _ in range(SETTINGS.worker_max_attempts):
        db.execute(update(Document).values(run_after=datetime.now(UTC) - timedelta(seconds=1)))
        db.commit()
        assert queue.claim_next(db, "w1") == doc.id
        run(db, doc.id, "w1", storage, llm=FakeLLM(fail_times=99))

    doc = reload(db, doc.id)
    assert doc.status == DocumentStatus.ERROR
    assert doc.attempts == SETTINGS.worker_max_attempts


def test_unreadable_file_fails_without_retry(db, storage):
    [doc] = make_docs(db, storage, 1, content="   ")
    queue.claim_next(db, "w1")
    run(db, doc.id, "w1", storage)

    doc = reload(db, doc.id)
    assert doc.status == DocumentStatus.ERROR
    assert doc.attempts == 1


def test_stale_job_is_requeued_and_claimed_again(db, storage):
    [doc] = make_docs(db, storage, 1)
    queue.claim_next(db, "dead-worker")
    # Worker "chết": heartbeat dừng từ 10 phút trước.
    db.execute(update(Document).values(locked_at=datetime.now(UTC) - timedelta(minutes=10)))
    db.commit()

    assert queue.requeue_stale(db, lease_seconds=300, max_attempts=3) == 1
    assert queue.claim_next(db, "w2") == doc.id


def test_worker_that_lost_its_job_mid_run_cannot_write(db, storage, session_factory):
    [doc] = make_docs(db, storage, 1, content="Câu số một rất dài. " * 300)
    queue.claim_next(db, "slow-worker")

    class StallingLLM(FakeLLM):
        def embed(self, texts):
            # Trong lúc worker chậm đang tính embedding, việc bị thu hồi và giao cho w2.
            if self.calls == 0:
                with session_factory() as other:
                    other.execute(update(Document).values(locked_by="w2", status=DocumentStatus.PARSING))
                    other.commit()
            return super().embed(texts)

    run(db, doc.id, "slow-worker", storage, llm=StallingLLM())

    doc = reload(db, doc.id)
    assert (doc.locked_by, doc.status, doc.n_chunks) == ("w2", DocumentStatus.PARSING, 0)
    assert db.scalar(select(Chunk.id).where(Chunk.document_id == doc.id)) is None


def test_shutdown_releases_job_without_counting_attempt(db, storage):
    [doc] = make_docs(db, storage, 1)
    queue.claim_next(db, "w1")
    with pytest.raises(Interrupted):
        run(db, doc.id, "w1", storage, should_stop=lambda: True)

    doc = reload(db, doc.id)
    assert (doc.status, doc.attempts, doc.locked_by) == (DocumentStatus.QUEUED, 0, None)


def test_deleted_while_processing_is_dropped_quietly(db, storage, session_factory):
    [doc] = make_docs(db, storage, 1, content="Câu số một rất dài. " * 300)
    doc_id = doc.id
    queue.claim_next(db, "w1")

    class DeletingLLM(FakeLLM):
        def embed(self, texts):
            # Người dùng xoá tài liệu trong lúc worker đang tính embedding.
            if self.calls == 0:
                with session_factory() as api:
                    api.execute(text("DELETE FROM documents WHERE id = :id"), {"id": doc_id})
                    api.commit()
            return super().embed(texts)

    run(db, doc_id, "w1", storage, llm=DeletingLLM())  # không ném lỗi
    assert db.scalar(select(Chunk.id).where(Chunk.document_id == doc_id)) is None


def test_heartbeat_keeps_lease_alive_only_while_owned(db, storage, session_factory):
    [doc] = make_docs(db, storage, 1)
    queue.claim_next(db, "w1")
    old = datetime.now(UTC) - timedelta(minutes=10)
    db.execute(update(Document).values(locked_at=old))
    db.commit()

    with queue.Heartbeat(session_factory, doc.id, "w1", interval_seconds=0.05):
        time.sleep(0.3)
    assert reload(db, doc.id).locked_at > old + timedelta(minutes=9)
    # Không còn giữ việc thì heartbeat không gia hạn nữa.
    assert queue.requeue_stale(db, lease_seconds=300, max_attempts=3) == 0

    db.execute(update(Document).values(locked_by="w2", locked_at=old))
    db.commit()
    with queue.Heartbeat(session_factory, doc.id, "w1", interval_seconds=0.05):
        time.sleep(0.3)
    assert reload(db, doc.id).locked_at == old
