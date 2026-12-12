"""Chia chunk cho văn bản quy phạm pháp luật theo cấu trúc Chương › Mục › Điều › Khoản › Điểm.

Khác với cách chia chung (gộp đoạn tới khi đủ độ dài):
- Chunk không bao giờ chứa hai Điều. Điều ngắn nằm trọn một chunk; Điều dài được tách tại ranh giới
  Khoản, Khoản quá dài mới tách tiếp theo Điểm rồi theo câu.
- Mỗi chunk mang tiêu đề ngữ cảnh ("Luật Doanh nghiệp số 59/2020/QH14 › Chương V. Công ty cổ phần ›
  Điều 120. …") được đưa vào embedding và chỉ mục từ khóa. Nhờ vậy, đoạn "3. Trong thời hạn 03 năm…"
  vẫn biết mình thuộc Điều nào, luật nào.
- Vị trí (Điều, Khoản) được lưu vào metadata để hiển thị trích dẫn và để lọc khi câu hỏi nêu số điều.
- Bỏ nhiễu của bản PDF: chú thích và số trang (cỡ chữ nhỏ hơn thân văn bản), dòng "CÔNG BÁO/Số…",
  thông tin chữ ký số.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import PurePath

from app.rag.chunking import Chunk, pack, split_long
from app.rag.parsing import Block

_ARTICLE = re.compile(r"^Điều\s+(\d+)([a-zđ]?)\s*[.:]\s*(.*)$")
_CHAPTER = re.compile(r"^Chương\s+([IVXLCDM]+|\d+)\b\.?\s*(.*)$")
_SECTION = re.compile(r"^Mục\s+(\d+)\b\.?\s*(.*)$")
_CLAUSE = re.compile(r"^(\d+[a-zđ]?)\.\s+\S")
_POINT = re.compile(r"^[a-zđ]\d?\)\s+\S")
_NOISE = [
    re.compile(p)
    for p in [
        r"^\d*\s*CÔNG BÁO\s*/.*$",  # tiêu đề trang Công báo, có thể kèm số trang ở đầu hoặc cuối
        r"^Người ký:.*$",
        r"^(Email|Cơ quan|Thời gian ký):.*$",
        r"^\d{1,4}$",  # số trang đứng riêng một dòng
        r"^[_\-–—.\s]{3,}$",  # gạch trang trí
    ]
]
_LAW_NUMBER = re.compile(r"\bsố[:\s]*(\d+/\d{4}/QH\d+)", re.IGNORECASE)
# Câu hỏi nêu số điều: "Điều 120", "điều 5a"
_QUERY_ARTICLE = re.compile(r"\bđiều\s+(\d+[a-zđ]?)\b", re.IGNORECASE)

# Chỉ dùng cách chia này khi văn bản có ít nhất chừng ấy tiêu đề Điều.
MIN_ARTICLES = 5


@dataclass
class _Para:
    kind: str  # chapter | section | article | clause | point | text
    text: str
    page: int | None
    label: str = ""
    title: str = ""
    title_open: bool = False  # tiêu đề Điều có thể còn xuống dòng


@dataclass
class _Article:
    number: str
    title: str
    page: int | None
    chapter: str | None
    section: str | None
    # Các nhóm theo Khoản: (số khoản hoặc None với phần mở đầu của Điều, các đoạn, trang)
    groups: list[tuple[str | None, list[str], int | None]] = field(default_factory=list)


def article_numbers_in(query: str) -> list[str]:
    """Các số điều được nêu trong câu hỏi, ví dụ "Điều 120 quy định gì" -> ["120"]."""
    return [m.lower() for m in _QUERY_ARTICLE.findall(query)]


def is_legal(blocks: list[Block]) -> bool:
    count = sum(1 for b in blocks for line in b.text.split("\n") if _ARTICLE.match(line.strip()))
    return count >= MIN_ARTICLES


def _sentence_case(text: str) -> str:
    text = " ".join(text.split())
    if text.isupper():
        text = text.lower()
    return text[:1].upper() + text[1:]


def _clean(blocks: list[Block]) -> list[tuple[str, int | None]]:
    """Các dòng chữ đã bỏ nhiễu, kèm số trang."""
    sizes = Counter()
    for b in blocks:
        if b.size is not None:
            sizes[b.size] += len(b.text)
    body = sizes.most_common(1)[0][0] if sizes else None
    lines: list[tuple[str, int | None]] = []
    for b in blocks:
        # Chú thích cuối trang và số trang có cỡ chữ nhỏ hơn thân văn bản.
        if body is not None and b.size is not None and b.size < body - 1:
            continue
        for line in b.text.split("\n"):
            line = " ".join(line.split())
            if line and not any(p.match(line) for p in _NOISE):
                lines.append((line, b.page))
    return lines


def _law_title(lines: list[tuple[str, int | None]], filename: str) -> str:
    head = [line for line, _ in lines[:80]]
    name = None
    for i, line in enumerate(head):
        if line == "LUẬT" and i + 1 < len(head):
            name = head[i + 1]
            break
        if line.startswith("LUẬT ") and line.isupper():
            name = line[5:]
            break
    title = f"Luật {_sentence_case(name)}" if name else PurePath(filename).stem
    number = _LAW_NUMBER.search(" ".join(head))
    return f"{title} số {number.group(1)}" if number else title


def _paragraphs(lines: list[tuple[str, int | None]]) -> list[_Para]:
    """Ghép các dòng bị ngắt thành đoạn, mỗi đoạn có loại (Chương, Điều, Khoản…)."""
    paras: list[_Para] = []
    last_article = 0
    for line, page in lines:
        if m := _ARTICLE.match(line):
            number = int(m.group(1))
            # Số điều phải tăng dần; "Điều 72. …" trích dẫn từ luật khác giữa chừng thì coi là chữ thường.
            if number >= last_article:
                last_article = number
                label = m.group(1) + m.group(2)
                paras.append(_Para("article", line, page, label, m.group(3), title_open=True))
                continue
        elif m := _CHAPTER.match(line):
            paras.append(_Para("chapter", line, page, f"Chương {m.group(1)}", m.group(2), title_open=True))
            continue
        elif m := _SECTION.match(line):
            paras.append(_Para("section", line, page, f"Mục {m.group(1)}", m.group(2), title_open=True))
            continue
        elif m := _CLAUSE.match(line):
            paras.append(_Para("clause", line, page, m.group(1)))
            continue
        elif _POINT.match(line):
            paras.append(_Para("point", line, page))
            continue

        prev = paras[-1] if paras else None
        if prev is None:
            paras.append(_Para("text", line, page))
        elif prev.kind in ("chapter", "section") and prev.title_open:
            # Tên Chương/Mục viết hoa, có thể nằm ở dòng sau ("Chương XIII" / "CHẾ ĐỘ SỬ DỤNG ĐẤT").
            if line.isupper():
                prev.title = f"{prev.title} {line}".strip()
                prev.text += " " + line
            else:
                prev.title_open = False
                paras.append(_Para("text", line, page))
        elif prev.kind == "article" and prev.title_open:
            # Tên Điều dài xuống dòng thì dòng sau bắt đầu bằng chữ thường; còn lại là nội dung Điều.
            if line[:1].islower():
                prev.title += " " + line
                prev.text += " " + line
            else:
                prev.title_open = False
                paras.append(_Para("text", line, page))
        else:
            prev.text += " " + line
    return paras


def _structure(paras: list[_Para]) -> tuple[list[tuple[str, int | None]], list[_Article]]:
    """(các đoạn trước Điều đầu tiên, các Điều)."""
    preamble: list[tuple[str, int | None]] = []
    articles: list[_Article] = []
    chapter = section = None
    for p in paras:
        if p.kind == "chapter":
            chapter = f"{p.label}. {_sentence_case(p.title)}" if p.title else p.label
            section = None
        elif p.kind == "section":
            section = f"{p.label}. {_sentence_case(p.title)}" if p.title else p.label
        elif p.kind == "article":
            article = _Article(p.label, " ".join(p.title.split()), p.page, chapter, section)
            article.groups.append((None, [f"Điều {p.label}. {article.title}".strip()], p.page))
            articles.append(article)
        elif not articles:
            preamble.append((p.text, p.page))
        elif p.kind == "clause":
            articles[-1].groups.append((p.label, [p.text], p.page))
        else:  # điểm hoặc đoạn thường: thuộc Khoản (hoặc phần mở đầu của Điều) đang mở
            articles[-1].groups[-1][1].append(p.text)
    return preamble, articles


def _location(article: _Article, clauses: list[str], whole: bool) -> str:
    if whole or not clauses:
        return f"Điều {article.number}"
    if len(clauses) == 1:
        return f"Điều {article.number}, Khoản {clauses[0]}"
    return f"Điều {article.number}, Khoản {clauses[0]}–{clauses[-1]}"


def _article_chunks(law: str, article: _Article, max_chars: int) -> list[Chunk]:
    path = [law, article.chapter, article.section, f"Điều {article.number}. {article.title}".strip()]
    base_heading = " › ".join(x for x in path if x)
    clause_labels = [label for label, _, _ in article.groups if label]

    pieces: list[tuple[list[str | None], str, int | None]] = []  # (khoản, chữ, trang)
    current: list[str] = []
    current_labels: list[str | None] = []
    current_page: int | None = None

    def flush() -> None:
        nonlocal current, current_labels, current_page
        if current:
            pieces.append((current_labels, "\n".join(current), current_page))
        current, current_labels, current_page = [], [], None

    for label, paras, page in article.groups:
        text = "\n".join(paras)
        if len(text) > max_chars:
            # Khoản quá dài: tách theo Điểm/đoạn, đoạn quá dài thì tách theo câu. Phần đang gom dở (thường
            # là dòng tiêu đề Điều) được ghép vào đầu, để không thành một chunk chỉ có một dòng.
            parts = current + [s for para in paras for s in split_long(para, max_chars)]
            labels = [*current_labels, label]
            for i, chunk_text in enumerate(pack(parts, max_chars, sep="\n")):
                pieces.append(
                    (labels if i == 0 else [label], chunk_text, current_page if i == 0 and current else page)
                )
            current, current_labels, current_page = [], [], None
            continue
        if current and len("\n".join(current)) + 1 + len(text) > max_chars:
            flush()
        if not current:
            current_page = page
        current.extend(paras)
        current_labels.append(label)
    flush()

    chunks = []
    for labels, text, page in pieces:
        clauses = list(dict.fromkeys(label for label in labels if label))
        whole = len(pieces) == 1
        location = _location(article, clauses, whole)
        heading = base_heading if whole or not clauses else f"{base_heading} › {location.split(', ', 1)[1]}"
        meta = {
            "law": law,
            "chapter": article.chapter,
            "section": article.section,
            "article": article.number,
            "article_title": article.title,
            "clauses": clauses if not whole else clause_labels,
            "location": location,
            "heading": heading,
        }
        chunks.append(Chunk(text, page, heading=heading, meta=meta))
    return chunks


def chunk_legal(blocks: list[Block], filename: str, max_chars: int = 1200) -> list[Chunk]:
    lines = _clean(blocks)
    # Tên luật lấy từ văn bản gốc: khối tiêu đề có thể bị loại khi lọc theo cỡ chữ.
    raw = [(" ".join(line.split()), b.page) for b in blocks for line in b.text.splitlines() if line.strip()]
    law = _law_title(raw, filename)
    preamble, articles = _structure(_paragraphs(lines))

    chunks: list[Chunk] = []
    if preamble:
        parts = [s for text, _ in preamble for s in split_long(text, max_chars)]
        page = preamble[0][1]
        meta = {"law": law, "location": "Phần mở đầu", "heading": law}
        chunks.extend(Chunk(t, page, heading=law, meta=meta) for t in pack(parts, max_chars, sep="\n"))
    for article in articles:
        chunks.extend(_article_chunks(law, article, max_chars))
    return chunks
