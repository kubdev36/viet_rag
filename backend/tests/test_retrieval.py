"""Tìm kiếm trên một, nhiều hoặc tất cả bộ tài liệu (PostgreSQL thật, xem tests/conftest.py)."""

import pytest

from app.core.config import settings
from app.models import Chunk, Document, KnowledgeBase
from app.rag import keywords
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


# --- Tìm theo từ khóa (BM25) và tìm kiếm lai -------------------------------------------------------


@pytest.fixture
def laws(db, monkeypatch):
    """Ba chunk trong một bộ tài liệu; vector xếp "thuế" > "đất" > "góp vốn", từ khóa thì khác."""
    monkeypatch.setattr(retrieval, "get_llm", lambda: FixedLLM())
    kb = KnowledgeBase(name="Luật")
    db.add(kb)
    db.flush()
    doc = Document(kb_id=kb.id, filename="luat.pdf", status="done", n_chunks=3)
    db.add(doc)
    db.flush()
    contents = [
        ("Thuế thu nhập được tính theo năm.", vec(1.0)),
        ("Thời hạn sử dụng đất ở là ổn định lâu dài.", vec(0.8, 0.6)),
        ("Thành viên phải góp vốn trong thời hạn 90 ngày.", vec(0.0, 1.0)),
    ]
    for i, (content, embedding) in enumerate(contents):
        db.add(
            Chunk(
                document_id=doc.id,
                kb_id=kb.id,
                ord=i,
                content=content,
                embedding=embedding,
                **keywords.index_fields(content, settings.keyword_tokenizer),
            )
        )
    db.commit()
    return kb.id


def test_keyword_mode_ranks_by_bm25(db, laws):
    hits = retrieval.search(db, "góp vốn bao nhiêu ngày?", top_k=3, mode="keyword")
    assert hits[0].content.startswith("Thành viên phải góp vốn")
    assert hits[0].keyword_score > 0
    # Điểm hiển thị vẫn là độ tương đồng cosine, kể cả khi xếp theo từ khóa.
    assert hits[0].score == pytest.approx(0.0)


def test_keyword_mode_skips_chunks_without_query_terms(db, laws):
    hits = retrieval.search(db, "góp vốn", top_k=3, mode="keyword")
    assert [h.content for h in hits] == ["Thành viên phải góp vốn trong thời hạn 90 ngày."]


def test_hybrid_lifts_keyword_match_above_vector_only_results(db, laws):
    vector = retrieval.search(db, "góp vốn", top_k=3, mode="vector")
    hybrid = retrieval.search(db, "góp vốn", top_k=3, mode="hybrid")
    assert vector[-1].content.startswith("Thành viên phải góp vốn")
    assert hybrid[0].content.startswith("Thành viên phải góp vốn")
    assert [h.keyword_score is not None for h in hybrid] == [True, False, False]


def test_keyword_search_respects_dataset_filter(db, laws, kbs):
    hits = retrieval.search(db, "góp vốn", top_k=3, mode="keyword", kb_ids=[kbs["A"]])
    assert hits == []


def test_min_score_applies_to_keyword_matches_too(db, laws):
    assert retrieval.search(db, "góp vốn", top_k=3, mode="keyword", min_score=0.5) == []
