"""Chia các khối văn bản thành chunk có độ dài giới hạn.

Chiến lược giai đoạn 1 ("general"): gộp các đoạn liền nhau cho tới khi đủ max_chars,
đoạn quá dài thì tách theo câu rồi theo từ; chunk sau lặp lại một ít đuôi chunk trước.
Văn bản pháp luật được chia theo cấu trúc Điều/Khoản ở app/rag/legal.py.

Đơn vị là ký tự, không phải token: đơn giản và đủ dùng lúc đầu.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.rag.parsing import Block

_SENTENCE_END = re.compile(r"(?<=[.!?…;:])\s+")


@dataclass
class Chunk:
    text: str
    page: int | None = None
    # Tiêu đề ngữ cảnh (ví dụ "Luật … › Chương … › Điều …"): không hiển thị như nội dung nhưng được đưa
    # vào embedding và chỉ mục từ khóa.
    heading: str | None = None
    meta: dict | None = None

    @property
    def search_text(self) -> str:
        return search_text(self.text, self.meta)


def search_text(content: str, meta: dict | None) -> str:
    """Chữ dùng để tạo embedding và chỉ mục từ khóa: tiêu đề ngữ cảnh (nếu có) và nội dung."""
    heading = (meta or {}).get("heading")
    return f"{heading}\n{content}" if heading else content


def chunk_blocks(blocks: Iterable[Block], max_chars: int = 1200, overlap_chars: int = 150) -> list[Chunk]:
    if max_chars <= 0:
        raise ValueError("max_chars phải lớn hơn 0")

    pieces: list[tuple[str, int | None]] = []
    for block in blocks:
        text = " ".join(block.text.split())
        if text:
            pieces.extend((p, block.page) for p in split_long(text, max_chars))

    chunks: list[Chunk] = []
    current, current_page = "", None
    for text, page in pieces:
        if not current:
            current, current_page = text, page
        elif len(current) + 1 + len(text) <= max_chars:
            current += "\n" + text
        else:
            chunks.append(Chunk(current, current_page))
            tail = _tail(current, overlap_chars)
            current = f"{tail}\n{text}" if tail and len(tail) + 1 + len(text) <= max_chars else text
            current_page = page
    if current:
        chunks.append(Chunk(current, current_page))
    return chunks


def split_long(text: str, max_chars: int) -> list[str]:
    """Tách đoạn dài theo câu; câu vẫn quá dài thì tách theo từ."""
    if len(text) <= max_chars:
        return [text]
    return pack(
        (piece for sentence in _SENTENCE_END.split(text) for piece in _split_words(sentence, max_chars)),
        max_chars,
    )


def _split_words(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    words: list[str] = []
    for word in text.split(" "):
        while len(word) > max_chars:  # "từ" cực dài, ví dụ URL
            words.append(word[:max_chars])
            word = word[max_chars:]
        if word:
            words.append(word)
    return pack(words, max_chars)


def pack(parts: Iterable[str], max_chars: int, sep: str = " ") -> list[str]:
    """Gộp các phần liền nhau thành khối không quá max_chars (phần đơn lẻ dài hơn thì giữ nguyên)."""
    out: list[str] = []
    current = ""
    for part in parts:
        if not current:
            current = part
        elif len(current) + len(sep) + len(part) <= max_chars:
            current += sep + part
        else:
            out.append(current)
            current = part
    if current:
        out.append(current)
    return out


def _tail(text: str, n: int) -> str:
    """Lấy khoảng n ký tự cuối, bắt đầu từ đầu một từ. Chunk ngắn hơn n thì không lặp."""
    if n <= 0 or len(text) <= n:
        return ""
    tail = text[-n:]
    space = tail.find(" ")
    return tail[space + 1 :] if space != -1 else tail
