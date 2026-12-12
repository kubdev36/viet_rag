"""Tìm kiếm trên một, nhiều hoặc tất cả bộ tài liệu (PostgreSQL thật, xem tests/conftest.py)."""

import json

import httpx
import pytest

from app.core.config import settings
from app.llm.rerank import HttpReranker, RerankUnavailable
from app.models import Chunk, Document, KnowledgeBase
from app.rag import keywords
from app.services import chat, retrieval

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


# --- Rerank -----------------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def no_reranker(monkeypatch):
    """Mặc định không rerank, kể cả khi máy chạy kiểm thử có cấu hình RERANK_URL."""
    monkeypatch.setattr(retrieval, "get_reranker", lambda: None)


class KeywordReranker:
    """Điểm cao cho đoạn chứa từ "góp vốn"; ghi lại văn bản nhận được."""

    def __init__(self):
        self.seen: list[str] = []

    def rerank(self, query, documents):
        self.seen = documents
        return [0.9 if "góp vốn" in d else 0.1 for d in documents]


class BrokenReranker:
    def rerank(self, query, documents):
        raise RerankUnavailable("tắt")


def test_rerank_reorders_candidates_and_reports_scores(db, laws, monkeypatch):
    reranker = KeywordReranker()
    monkeypatch.setattr(retrieval, "get_reranker", lambda: reranker)
    hits = retrieval.search(db, "thời hạn", top_k=2, mode="vector")
    # Vector xếp "góp vốn" cuối cùng; rerank đưa nó lên đầu dù top_k = 2 (ứng viên lấy dư rồi mới cắt).
    assert hits[0].content.startswith("Thành viên phải góp vốn")
    assert [h.rerank_score for h in hits] == [0.9, 0.1]
    assert len(reranker.seen) == 3


def test_rerank_sees_contextual_heading(db, laws, monkeypatch):
    chunk = db.query(Chunk).filter(Chunk.content.startswith("Thành viên")).one()
    chunk.meta = {"heading": "Luật Doanh nghiệp › Điều 47", "article": "47"}
    db.commit()
    reranker = KeywordReranker()
    monkeypatch.setattr(retrieval, "get_reranker", lambda: reranker)
    retrieval.search(db, "góp vốn", top_k=3)
    assert "Luật Doanh nghiệp › Điều 47\nThành viên phải góp vốn trong thời hạn 90 ngày." in reranker.seen


def test_rerank_failure_keeps_fused_order(db, laws, monkeypatch):
    expected = [h.content for h in retrieval.search(db, "góp vốn", top_k=3)]
    monkeypatch.setattr(retrieval, "get_reranker", lambda: BrokenReranker())
    hits = retrieval.search(db, "góp vốn", top_k=3)
    assert [h.content for h in hits] == expected
    assert all(h.rerank_score is None for h in hits)


def test_rerank_can_be_turned_off_per_request(db, laws, monkeypatch):
    reranker = KeywordReranker()
    monkeypatch.setattr(retrieval, "get_reranker", lambda: reranker)
    hits = retrieval.search(db, "thời hạn", top_k=3, mode="vector", rerank=False)
    assert hits[0].content.startswith("Thuế")
    assert reranker.seen == []


def test_chat_says_not_found_when_no_passage_passes_rerank_threshold(db, laws, monkeypatch):
    class LowReranker:
        def rerank(self, query, documents):
            return [0.05] * len(documents)

    class NoChat(FixedLLM):
        def chat(self, messages):
            raise AssertionError("không được gọi LLM khi không có đoạn nào liên quan")

    monkeypatch.setattr(retrieval, "get_reranker", lambda: LowReranker())
    monkeypatch.setattr(retrieval, "get_llm", lambda: NoChat())
    monkeypatch.setattr(chat, "get_llm", lambda: NoChat())
    monkeypatch.setattr(settings, "rerank_min_score", 0.2)
    response = chat.answer(db, "giá vàng hôm nay?", top_k=3)
    assert response.answer == chat.NOT_FOUND
    assert response.sources and not any(s.cited for s in response.sources)


def test_http_reranker_maps_logits_to_unit_scores_in_input_order():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["documents"] == ["a", "b"]
        # Dịch vụ trả kết quả đã sắp xếp theo điểm, không theo thứ tự gửi đi.
        return httpx.Response(
            200,
            json={"results": [{"index": 1, "relevance_score": 2.0}, {"index": 0, "relevance_score": -2.0}]},
        )

    reranker = HttpReranker("http://rerank", "m", 5.0, scores_are_logits=True)
    reranker._client = httpx.Client(base_url="http://rerank", transport=httpx.MockTransport(handler))
    scores = reranker.rerank("q", ["a", "b"])
    assert scores == [pytest.approx(0.1192, abs=1e-4), pytest.approx(0.8808, abs=1e-4)]


def test_http_reranker_raises_unavailable_on_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    reranker = HttpReranker("http://rerank", "m", 5.0, scores_are_logits=True)
    reranker._client = httpx.Client(base_url="http://rerank", transport=httpx.MockTransport(handler))
    with pytest.raises(RerankUnavailable):
        reranker.rerank("q", ["a"])
