"""Tìm kiếm trên một, nhiều hoặc tất cả bộ tài liệu (PostgreSQL thật, xem tests/conftest.py)."""

import pytest

from app.core.config import settings
from app.models import Chunk, Document, KnowledgeBase
from app.services import retrieval

DIM = settings.embed_dim


def vec(*head: float) -> list[float]:
    return [*head] + [0.0] * (DIM - len(head))


class FixedLLM:
    """Câu hỏi luôn được nhúng thành vector [1, 0, 0, ...]."""

    def embed(self, texts):
        return [vec(1.0) for _ in texts]

    def chat(self, messages):  # pragma: no cover - không dùng
        raise NotImplementedError


@pytest.fixture
def kbs(db, monkeypatch):
    monkeypatch.setattr(retrieval, "get_llm", lambda: FixedLLM())
    result = {}
    # Bộ A khớp câu hỏi nhất, rồi tới B, rồi C.
    for name, embedding in [("A", vec(1.0)), ("B", vec(0.8, 0.6)), ("C", vec(0.0, 1.0))]:
        kb = KnowledgeBase(name=name)
        db.add(kb)
        db.flush()
        doc = Document(kb_id=kb.id, filename=f"{name}.txt", status="done", n_chunks=1)
        db.add(doc)
        db.flush()
        db.add(Chunk(document_id=doc.id, kb_id=kb.id, ord=0, content=f"Nội dung {name}", embedding=embedding))
        result[name] = kb.id
    db.commit()
    return result


def test_search_all_datasets_ranks_across_them(db, kbs):
    hits = retrieval.search(db, "câu hỏi", top_k=10)
    assert [h.kb_name for h in hits] == ["A", "B", "C"]
    assert hits[0].score == pytest.approx(1.0)
    assert hits[0].kb_id == kbs["A"]


def test_search_limited_to_selected_datasets(db, kbs):
    hits = retrieval.search(db, "câu hỏi", top_k=10, kb_ids=[kbs["B"], kbs["C"]])
    assert [h.kb_name for h in hits] == ["B", "C"]


def test_search_min_score_filters_weak_matches(db, kbs):
    hits = retrieval.search(db, "câu hỏi", top_k=10, min_score=0.5)
    assert [h.kb_name for h in hits] == ["A", "B"]


def test_duplicate_content_across_datasets_is_returned_once(db, kbs):
    # Bộ D chứa đúng nội dung của bộ A (cùng một tệp tải lên hai nơi).
    kb = KnowledgeBase(name="D")
    db.add(kb)
    db.flush()
    doc = Document(kb_id=kb.id, filename="A.txt", status="done", n_chunks=1)
    db.add(doc)
    db.flush()
    db.add(Chunk(document_id=doc.id, kb_id=kb.id, ord=0, content="Nội dung  A", embedding=vec(1.0)))
    db.commit()

    hits = retrieval.search(db, "câu hỏi", top_k=3)
    assert [h.content for h in hits] == ["Nội dung A", "Nội dung B", "Nội dung C"]
