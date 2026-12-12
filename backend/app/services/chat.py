"""Trả lời câu hỏi dựa trên các chunk tìm được, kèm trích dẫn [n]."""

import re
import uuid

from sqlalchemy.orm import Session

from app.llm import get_llm
from app.rag.prompts import ANSWER_SYSTEM_PROMPT, build_answer_prompt
from app.schemas.retrieval import ChatResponse, ChatSource, SearchHit
from app.services import retrieval

_CITATION = re.compile(r"\[(\d+)\]")


def _label(hit: SearchHit) -> str:
    return hit.filename + (f", trang {hit.page}" if hit.page else "")


def answer(db: Session, kb_id: uuid.UUID, question: str, top_k: int) -> ChatResponse:
    hits = retrieval.search(db, kb_id, question, top_k)
    if not hits:
        return ChatResponse(answer="Bộ tài liệu này chưa có nội dung nào để tìm.", sources=[])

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
