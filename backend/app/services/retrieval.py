"""Tìm kiếm chunk liên quan tới câu hỏi, trong một số bộ tài liệu hoặc tất cả.

Ba chế độ:
- "vector": độ tương đồng cosine giữa embedding câu hỏi và chunk (pgvector).
- "keyword": BM25 trên từ khóa đã tách từ tiếng Việt (app/rag/keywords.py), tính ngay trong PostgreSQL.
- "hybrid": lấy ứng viên từ cả hai rồi gộp thứ hạng bằng Reciprocal Rank Fusion (RRF). Nếu câu hỏi
  nêu số điều ("Điều 120 quy định gì"), các chunk của đúng Điều đó (theo metadata của văn bản pháp luật)
  là danh sách thứ ba được gộp vào.

Ở mọi chế độ, SearchHit.score là độ tương đồng cosine, nên ngưỡng min_score luôn có cùng một nghĩa;
thứ tự kết quả mới phụ thuộc chế độ.

Rerank (nếu có cấu hình RERANK_URL): khoảng 20 ứng viên đầu, sau khi bỏ trùng, được cross-encoder chấm
lại (app/llm/rerank.py) và xếp theo điểm đó. Dịch vụ rerank lỗi thì giữ thứ tự cũ thay vì báo lỗi.

Viết lại câu hỏi (QUERY_REWRITE, thử nghiệm): LLM chuyển cách nói đời thường sang từ ngữ mà tài liệu
đang tìm thường dùng (với luật: "sang tên" -> "đăng ký biến động"); lĩnh vực suy ra từ tên các tài liệu
trong phạm vi tìm. Câu viết lại chỉ là nguồn ứng viên thêm: vẫn tìm bằng câu gốc, gộp cả hai bằng RRF, và
điểm rerank là điểm cao hơn trong hai lần chấm. LLM lỗi thì tìm như bình thường.
"""

import logging
import uuid
from collections.abc import Sequence
from typing import Literal

from sqlalchemy import bindparam, select, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Session

from app.core.config import settings
from app.llm import LLMUnavailable, get_llm
from app.llm.rerank import RerankUnavailable, get_reranker
from app.models import Chunk, Document, KnowledgeBase
from app.rag import keywords, legal
from app.rag.chunking import search_text
from app.rag.prompts import REWRITE_SYSTEM_PROMPT, build_rewrite_prompt
from app.schemas.retrieval import SearchHit

log = logging.getLogger(__name__)

SearchMode = Literal["vector", "keyword", "hybrid"]

# Mỗi danh sách ứng viên lấy dư so với top_k: để còn đủ kết quả sau khi bỏ chunk trùng nội dung và
# lọc theo ngưỡng, và để RRF có đủ thứ hạng của cả hai phía.
_OVERFETCH = 4
_MIN_POOL = 20

# BM25 (Okapi) trong một câu SQL. Ứng viên là các chunk chứa ít nhất một từ của câu hỏi (dùng chỉ mục
# GIN). Mọi chunk chứa từ t đều nằm trong tập ứng viên, nên số chunk chứa t (df) đếm trên tập này là
# chính xác. N và độ dài trung bình tính trên đúng phạm vi đang tìm (các bộ tài liệu được chọn).
_BM25_SQL = """
WITH scope AS (
    SELECT count(*) AS n, avg(n_tokens) AS avgdl
    FROM chunks
    WHERE search_tokens IS NOT NULL AND enabled {kb_filter}
),
cand AS (
    SELECT id, search_tokens, n_tokens
    FROM chunks
    WHERE search_tokens @@ CAST(:tsquery AS tsquery) AND enabled {kb_filter}
),
tf AS (
    SELECT c.id, c.n_tokens, u.lexeme, coalesce(array_length(u.positions, 1), 1) AS tf
    FROM cand c, unnest(c.search_tokens) AS u
    WHERE u.lexeme = ANY(:terms)
),
df AS (
    SELECT lexeme, count(*) AS df FROM tf GROUP BY lexeme
)
SELECT tf.id,
       sum(
           ln(1 + (s.n - df.df + 0.5) / (df.df + 0.5))
           * tf.tf * (:k1 + 1)
           / (tf.tf + :k1 * (1 - :b + :b * tf.n_tokens / s.avgdl))
       ) AS score
FROM tf JOIN df USING (lexeme) CROSS JOIN scope s
GROUP BY tf.id
ORDER BY score DESC, tf.id
LIMIT :limit
"""


def _vector_ranking(
    db: Session, query_vector: list[float], limit: int, kb_ids: Sequence[uuid.UUID] | None
) -> dict[uuid.UUID, float]:
    """id chunk -> độ tương đồng cosine, theo thứ tự giảm dần."""
    distance = Chunk.embedding.cosine_distance(query_vector)
    stmt = select(Chunk.id, distance).where(Chunk.enabled).order_by(distance).limit(limit)
    if kb_ids is not None:
        stmt = stmt.where(Chunk.kb_id.in_(kb_ids))
    return {chunk_id: 1 - float(dist) for chunk_id, dist in db.execute(stmt)}


def _keyword_ranking(
    db: Session, query: str, limit: int, kb_ids: Sequence[uuid.UUID] | None
) -> dict[uuid.UUID, float]:
    """id chunk -> điểm BM25, theo thứ tự giảm dần."""
    terms = keywords.query_terms(query, settings.keyword_tokenizer)
    if not terms:
        return {}
    params: dict = {
        "tsquery": keywords.to_tsquery(terms),
        "terms": terms,
        "k1": settings.bm25_k1,
        "b": settings.bm25_b,
        "limit": limit,
    }
    kb_filter = ""
    binds = []
    if kb_ids is not None:
        kb_filter = "AND kb_id = ANY(:kb_ids)"
        params["kb_ids"] = list(kb_ids)
        binds.append(bindparam("kb_ids", type_=ARRAY(UUID(as_uuid=True))))
    stmt = text(_BM25_SQL.format(kb_filter=kb_filter)).bindparams(*binds)
    return {chunk_id: float(score) for chunk_id, score in db.execute(stmt, params)}


def _article_ranking(
    db: Session,
    query_vector: list[float],
    articles: list[str],
    limit: int,
    kb_ids: Sequence[uuid.UUID] | None,
) -> dict[uuid.UUID, float]:
    """Các chunk thuộc những Điều được nêu trong câu hỏi, xếp theo độ tương đồng cosine.

    Hai luật có thể cùng có "Điều 177"; xếp theo vector thì chunk có tiêu đề ngữ cảnh khớp tên luật trong
    câu hỏi đứng trước.
    """
    distance = Chunk.embedding.cosine_distance(query_vector)
    stmt = (
        select(Chunk.id, distance)
        .where(Chunk.meta["article"].astext.in_(articles), Chunk.enabled)
        .order_by(distance)
        .limit(limit)
    )
    if kb_ids is not None:
        stmt = stmt.where(Chunk.kb_id.in_(kb_ids))
    return {chunk_id: 1 - float(dist) for chunk_id, dist in db.execute(stmt)}


def _source_names(db: Session, kb_ids: Sequence[uuid.UUID] | None, limit: int = 20) -> list[str]:
    """Tên các tài liệu trong phạm vi tìm: tên văn bản (với luật) hoặc tên tệp bỏ đuôi."""
    law = (
        select(Chunk.meta["law"].astext)
        .where(Chunk.document_id == Document.id, Chunk.meta["law"].astext.is_not(None))
        .limit(1)
        .scalar_subquery()
    )
    stmt = select(Document.filename, law).where(Document.status == "done").order_by(Document.created_at)
    if kb_ids is not None:
        stmt = stmt.where(Document.kb_id.in_(kb_ids))
    names: list[str] = []
    for filename, title in db.execute(stmt.limit(limit)):
        name = title or filename.rsplit(".", 1)[0].replace("-", " ").replace("_", " ")
        if name not in names:
            names.append(name)
    return names


def rewrite_query(query: str, sources: list[str]) -> str | None:
    """Câu hỏi diễn đạt lại bằng từ ngữ của tài liệu; None nếu không viết lại được hoặc giống câu gốc."""
    try:
        reply = get_llm().chat(
            [
                {"role": "system", "content": REWRITE_SYSTEM_PROMPT},
                {"role": "user", "content": build_rewrite_prompt(query, sources)},
            ],
            max_tokens=80,
        )
    except LLMUnavailable as e:
        log.warning("Bỏ qua viết lại câu hỏi: %s", e)
        return None
    lines = [line.strip() for line in reply.strip().splitlines() if line.strip()]
    rewritten = lines[0].removeprefix("Truy vấn:").strip().strip('"') if lines else ""
    if not rewritten or rewritten.casefold() == query.strip().casefold():
        return None
    log.info("Viết lại câu hỏi: %r -> %r", query, rewritten)
    return rewritten


def _fuse(rankings: Sequence[tuple[Sequence[uuid.UUID], float]]) -> list[uuid.UUID]:
    """Reciprocal Rank Fusion có trọng số: điểm = tổng trọng_số / (k + thứ hạng) trên các danh sách."""
    scores: dict[uuid.UUID, float] = {}
    for ranking, weight in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + weight / (settings.rrf_k + rank)
    return sorted(scores, key=lambda cid: scores[cid], reverse=True)


def _similarities(db: Session, query_vector: list[float], ids: list[uuid.UUID]) -> dict[uuid.UUID, float]:
    if not ids:
        return {}
    distance = Chunk.embedding.cosine_distance(query_vector)
    return {cid: 1 - float(d) for cid, d in db.execute(select(Chunk.id, distance).where(Chunk.id.in_(ids)))}


def search(
    db: Session,
    query: str,
    top_k: int,
    *,
    kb_ids: Sequence[uuid.UUID] | None = None,
    min_score: float = 0.0,
    mode: SearchMode | None = None,
    rerank: bool | None = None,
    rewrite: bool | None = None,
) -> list[SearchHit]:
    """kb_ids = None: tìm trong mọi bộ tài liệu. mode = None: theo settings.search_mode.

    rerank = None: rerank nếu máy chủ có cấu hình; False: tắt; True mà không có cấu hình thì bỏ qua.
    rewrite = None: theo settings.query_rewrite.
    """
    mode = mode or settings.search_mode
    reranker = get_reranker() if rerank is not False else None
    # Số kết quả lấy trước khi cắt còn top_k: nhiều hơn khi rerank, để cross-encoder có đủ ứng viên.
    n_candidates = max(top_k, settings.rerank_candidates) if reranker else top_k
    pool = max(_MIN_POOL, top_k * _OVERFETCH, n_candidates)
    # Câu hỏi nêu số điều đã có nhánh tìm theo điều; viết lại chỉ thêm rủi ro model đoán nội dung điều đó.
    want_rewrite = (settings.query_rewrite if rewrite is None else rewrite) and not legal.article_numbers_in(
        query
    )
    rewritten = rewrite_query(query, _source_names(db, kb_ids)) if want_rewrite else None
    queries = [query] if rewritten is None else [query, rewritten]
    vectors = get_llm().embed(queries)
    query_vector = vectors[0]

    # Mỗi câu (gốc, viết lại) cho một danh sách vector và một danh sách từ khóa. Điểm hiển thị (cosine,
    # BM25) luôn tính theo câu gốc.
    keyword_weight = settings.hybrid_keyword_weight if mode == "hybrid" else 1.0
    rankings: list[tuple[list[uuid.UUID], float]] = []
    by_vector: dict[uuid.UUID, float] = {}
    by_keyword: dict[uuid.UUID, float] = {}
    for i, (q, vector) in enumerate(zip(queries, vectors, strict=True)):
        if mode != "keyword":
            ranking = _vector_ranking(db, vector, pool, kb_ids)
            rankings.append((list(ranking), 1.0))
            by_vector = ranking if i == 0 else by_vector
        if mode != "vector":
            ranking = _keyword_ranking(db, q, pool, kb_ids)
            rankings.append((list(ranking), keyword_weight))
            by_keyword = ranking if i == 0 else by_keyword
    if mode == "hybrid" and (articles := legal.article_numbers_in(query)):
        by_article = _article_ranking(db, query_vector, articles, pool, kb_ids)
        rankings.append((list(by_article), 1.0))
        by_vector = {**by_article, **by_vector}  # để dùng lại độ tương đồng đã tính
    order = rankings[0][0] if len(rankings) == 1 else _fuse(rankings)

    similarity = dict(by_vector)
    similarity.update(_similarities(db, query_vector, [cid for cid in order if cid not in similarity]))
    order = [cid for cid in order if similarity[cid] >= min_score]

    rows = db.execute(
        select(Chunk, Document.filename, KnowledgeBase.name)
        .join(Document, Document.id == Chunk.document_id)
        .join(KnowledgeBase, KnowledgeBase.id == Chunk.kb_id)
        .where(Chunk.id.in_(order))
    ).all()
    by_id = {chunk.id: (chunk, filename, kb_name) for chunk, filename, kb_name in rows}

    hits: list[SearchHit] = []
    texts: list[str] = []  # văn bản gửi cho reranker: có tiêu đề ngữ cảnh như khi tạo embedding
    seen: set[str] = set()
    for cid in order:
        if cid not in by_id:
            continue
        chunk, filename, kb_name = by_id[cid]
        # Cùng một tệp được tải vào nhiều bộ tài liệu sẽ cho các chunk giống hệt nhau;
        # giữ bản xếp hạng cao nhất (đến trước) để không phí chỗ trong ngữ cảnh gửi cho LLM.
        key = " ".join(chunk.content.split())
        if key in seen:
            continue
        seen.add(key)
        keyword_score = by_keyword.get(cid)
        hits.append(
            SearchHit(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                kb_id=chunk.kb_id,
                kb_name=kb_name,
                filename=filename,
                page=chunk.page,
                content=chunk.content,
                score=round(similarity[cid], 4),
                keyword_score=round(keyword_score, 4) if keyword_score is not None else None,
                location=chunk.location,
                heading=chunk.heading,
            )
        )
        texts.append(search_text(chunk.content, chunk.meta))
        if len(hits) == n_candidates:
            break

    if reranker and hits:
        try:
            scores = reranker.rerank(query, texts)
            if rewritten is not None:
                # Đoạn luật có thể chỉ khớp với câu đã viết lại bằng thuật ngữ pháp lý.
                scores = [max(a, b) for a, b in zip(scores, reranker.rerank(rewritten, texts), strict=True)]
        except RerankUnavailable as e:
            log.warning("Bỏ qua rerank: %s", e)
        else:
            for hit, score in zip(hits, scores, strict=True):
                hit.rerank_score = round(score, 4)
            hits.sort(key=lambda h: h.rerank_score, reverse=True)  # sort ổn định: hoà điểm giữ thứ tự cũ
    return hits[:top_k]
