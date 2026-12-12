"""Sửa chunk bằng tay: sửa nội dung, bật/tắt, thêm, xoá (PostgreSQL thật, xem tests/conftest.py)."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.session import get_db
from app.llm import LLMUnavailable
from app.main import create_app
from app.models import Chunk, Document, KnowledgeBase
from app.rag import keywords
from app.services import chunks, retrieval

DIM = settings.embed_dim


def vec(*head: float) -> list[float]:
    return [*head] + [0.0] * (DIM - len(head))


class TopicLLM:
    """Câu hỏi luôn là vector [1, 0, …]; đoạn có chữ "cổ đông" (không phân biệt hoa) cũng vậy."""

    def __init__(self):
        self.embedded: list[str] = []

    def embed(self, texts):
        self.embedded.extend(texts)
        return [vec(1.0) if "cổ đông" in t.lower() or t == "câu hỏi" else vec(0.0, 1.0) for t in texts]

    def chat(self, messages):  # pragma: no cover - không dùng
        raise NotImplementedError


class DownLLM(TopicLLM):
    def embed(self, texts):
        raise LLMUnavailable("Ollama tắt")


@pytest.fixture
def llm(monkeypatch):
    model = TopicLLM()
    monkeypatch.setattr(chunks, "get_llm", lambda: model)
    monkeypatch.setattr(retrieval, "get_llm", lambda: model)
    monkeypatch.setattr(retrieval, "get_reranker", lambda: None)
    return model


@pytest.fixture
def doc(db, llm):
    kb = KnowledgeBase(name="Luật")
    db.add(kb)
    db.flush()
    document = Document(kb_id=kb.id, filename="luat.pdf", status="done", n_chunks=2)
    db.add(document)
    db.flush()
    rows = [
        ("Thuế thu nhập được tính theo năm.", vec(0.0, 1.0), None),
        ("Thành viên góp vốn trong 90 ngày.", vec(0.0, 1.0), {"heading": "Luật Doanh nghiệp › Điều 47"}),
    ]
    for i, (content, embedding, meta) in enumerate(rows):
        db.add(
            Chunk(
                document_id=document.id,
                kb_id=kb.id,
                ord=i,
                content=content,
                embedding=embedding,
                meta=meta,
                **keywords.index_fields(content, settings.keyword_tokenizer),
            )
        )
    db.commit()
    return document


def _chunk(db, doc, ord_: int) -> Chunk:
    return db.query(Chunk).filter(Chunk.document_id == doc.id, Chunk.ord == ord_).one()


def test_edit_content_reembeds_and_reindexes(db, doc, llm):
    chunk = _chunk(db, doc, 1)
    chunks.update_chunk(db, chunk, content="  Cổ đông sáng lập phải góp vốn trong 90 ngày. ")

    assert chunk.content == "Cổ đông sáng lập phải góp vốn trong 90 ngày."
    assert chunk.edited_at is not None
    # Embedding tính trên nội dung kèm tiêu đề ngữ cảnh, như lúc nạp tài liệu.
    assert llm.embedded == ["Luật Doanh nghiệp › Điều 47\nCổ đông sáng lập phải góp vốn trong 90 ngày."]
    # Vector mới (giống câu hỏi) và từ khóa mới đều có tác dụng ngay.
    assert retrieval.search(db, "câu hỏi", top_k=1, mode="vector")[0].chunk_id == chunk.id
    assert retrieval.search(db, "cổ đông sáng lập", top_k=1, mode="keyword")[0].chunk_id == chunk.id


def test_unchanged_content_is_not_reembedded(db, doc, llm):
    chunk = _chunk(db, doc, 0)
    chunks.update_chunk(db, chunk, content="Thuế thu nhập được tính theo năm.")
    assert llm.embedded == []
    assert chunk.edited_at is None


def test_embedding_failure_leaves_chunk_untouched(db, doc, monkeypatch):
    monkeypatch.setattr(chunks, "get_llm", lambda: DownLLM())
    chunk = _chunk(db, doc, 0)
    with pytest.raises(LLMUnavailable):
        chunks.update_chunk(db, chunk, content="Nội dung mới")
    db.rollback()
    db.refresh(chunk)
    assert chunk.content == "Thuế thu nhập được tính theo năm."
    assert chunk.edited_at is None


def test_disabled_chunk_is_excluded_from_every_search_mode(db, doc, llm):
    chunk = _chunk(db, doc, 1)
    chunks.update_chunk(db, chunk, enabled=False)
    for mode in ("vector", "keyword", "hybrid"):
        hits = retrieval.search(db, "góp vốn", top_k=5, mode=mode)
        assert chunk.id not in {h.chunk_id for h in hits}, mode
    chunks.update_chunk(db, chunk, enabled=True)
    assert chunk.id in {h.chunk_id for h in retrieval.search(db, "góp vốn", top_k=5, mode="keyword")}


def test_disabled_chunk_does_not_count_in_bm25_statistics(db, doc, llm):
    before = retrieval.search(db, "góp vốn", top_k=1, mode="keyword")[0].keyword_score
    chunks.update_chunk(db, _chunk(db, doc, 0), enabled=False)
    after = retrieval.search(db, "góp vốn", top_k=1, mode="keyword")[0].keyword_score
    # N giảm từ 2 xuống 1 nên IDF của "góp vốn" đổi: chunk tắt coi như không tồn tại.
    assert after != before


def test_create_and_delete_chunk_keep_count_in_sync(db, doc, llm):
    added = chunks.create_chunk(db, doc, "Hỏi: cổ đông là ai? Đáp: người sở hữu cổ phần.")
    assert added.ord == 2
    assert added.edited_at is not None
    db.refresh(doc)
    assert doc.n_chunks == 3
    assert retrieval.search(db, "câu hỏi", top_k=1, mode="vector")[0].chunk_id == added.id

    chunks.delete_chunk(db, added)
    db.refresh(doc)
    assert doc.n_chunks == 2


@pytest.mark.parametrize("content", ["", "   ", "x" * (chunks.MAX_CHARS + 1)])
def test_invalid_content_is_rejected(db, doc, content):
    with pytest.raises(chunks.ChunkEditError):
        chunks.update_chunk(db, _chunk(db, doc, 0), content=content)


def test_document_being_processed_cannot_be_edited(db, doc):
    doc.status = "embedding"
    db.commit()
    with pytest.raises(chunks.DocumentBusy):
        chunks.update_chunk(db, _chunk(db, doc, 0), enabled=False)


# --- API ----------------------------------------------------------------------------------------------


@pytest.fixture
def client(db):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_api_edit_chunk(client, doc, db):
    chunk = _chunk(db, doc, 0)
    r = client.patch(f"/api/chunks/{chunk.id}", json={"content": "Cổ đông được chia cổ tức."})
    assert r.status_code == 200
    assert r.json()["content"] == "Cổ đông được chia cổ tức."
    assert r.json()["edited_at"] is not None

    r = client.patch(f"/api/chunks/{chunk.id}", json={"enabled": False})
    assert r.json()["enabled"] is False


def test_api_rejects_empty_patch_and_blank_content(client, doc, db):
    chunk = _chunk(db, doc, 0)
    assert client.patch(f"/api/chunks/{chunk.id}", json={}).status_code == 422
    assert client.patch(f"/api/chunks/{chunk.id}", json={"content": "  "}).status_code == 422


def test_api_reports_model_outage_as_503(client, doc, db, monkeypatch):
    monkeypatch.setattr(chunks, "get_llm", lambda: DownLLM())
    chunk = _chunk(db, doc, 0)
    assert client.patch(f"/api/chunks/{chunk.id}", json={"content": "Mới"}).status_code == 503


def test_api_reprocess_asks_for_confirmation_when_chunks_were_edited(client, doc, db):
    assert client.post(f"/api/documents/{doc.id}/reprocess").status_code == 202  # chưa sửa gì

    doc.status = "done"
    db.commit()
    client.patch(f"/api/chunks/{_chunk(db, doc, 0).id}", json={"content": "Cổ đông được chia cổ tức."})
    r = client.post(f"/api/documents/{doc.id}/reprocess")
    assert r.status_code == 409
    assert "1 chunk đã sửa tay" in r.json()["detail"]
    assert client.post(f"/api/documents/{doc.id}/reprocess?force=true").status_code == 202


def test_disabled_chunk_also_counts_as_a_manual_change(db, doc):
    assert chunks.count_edited(db, doc) == 0
    chunks.update_chunk(db, _chunk(db, doc, 1), enabled=False)
    assert chunks.count_edited(db, doc) == 1


def test_api_create_and_delete_chunk(client, doc):
    r = client.post(f"/api/documents/{doc.id}/chunks", json={"content": "Câu hỏi thường gặp về cổ đông."})
    assert r.status_code == 201
    chunk_id = r.json()["id"]
    assert client.delete(f"/api/chunks/{chunk_id}").status_code == 204
    assert client.delete(f"/api/chunks/{chunk_id}").status_code == 404
