"""Trả lời câu hỏi dựa trên các chunk tìm được, kèm trích dẫn [n]."""

import re
import uuid
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.config import settings
from app.llm import get_llm
from app.rag.prompts import ANSWER_SYSTEM_PROMPT, build_answer_prompt
from app.schemas.retrieval import ChatResponse, ChatSource, SearchHit
from app.services import retrieval

_CITATION = re.compile(r"\[(\d+)\]")

NOT_FOUND = "Không tìm thấy thông tin liên quan trong tài liệu để trả lời câu hỏi này."


def _label(hit: SearchHit) -> str:
    where = hit.heading or hit.filename
    page = f", trang {hit.page}" if hit.page else ""
    return f"{where}{page} — tệp {hit.filename}, bộ tài liệu {hit.kb_name}"


def answer(
    db: Session, question: str, top_k: int, *, kb_ids: Sequence[uuid.UUID] | None = None
) -> ChatResponse:
    """kb_ids = None: hỏi trên mọi bộ tài liệu."""
    hits = retrieval.search(db, question, top_k, kb_ids=kb_ids)
    if not hits:
        return ChatResponse(answer="Chưa có tài liệu nào đã xử lý xong để tìm câu trả lời.", sources=[])
    # Điểm rerank đo "đoạn này có trả lời câu hỏi không", nên dùng làm ngưỡng tốt hơn độ tương đồng
    # cosine (câu không có đáp án vẫn có cosine cao). Không đoạn nào qua ngưỡng: không gọi LLM.
    if settings.rerank_min_score > 0:
        relevant = [h for h in hits if h.rerank_score is None or h.rerank_score >= settings.rerank_min_score]
        if not relevant:
            sources = [ChatSource(**h.model_dump(), n=i, cited=False) for i, h in enumerate(hits, start=1)]
            return ChatResponse(answer=NOT_FOUND, sources=sources)
        hits = relevant

    context = "\n\n".join(f"[{i}] (Nguồn: {_label(h)})\n{h.content}" for i, h in enumerate(hits, start=1))
    reply = get_llm().chat(
        [
            {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
            {"role": "user", "content": build_answer_prompt(context, question)},
        ]
    )
    cited = {int(n) for n in _CITATION.findall(reply)}
    sources = [ChatSource(**h.model_dump(), n=i, cited=i in cited) for i, h in enumerate(hits, start=1)]
    return ChatResponse(answer=reply, sources=sources)
