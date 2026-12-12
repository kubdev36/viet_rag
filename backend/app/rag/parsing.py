"""Đọc tài liệu thành các khối văn bản (block), giữ số trang nếu có.

Nhận nội dung file (bytes) thay vì đường dẫn, nên không phụ thuộc file nằm trên ổ đĩa hay kho S3.

Giai đoạn 1: PDF có sẵn chữ, DOCX, TXT, MD.
PDF scan (cần OCR) và bảng phức tạp để giai đoạn sau (tuần 13–15).
"""

import io
import re
from dataclasses import dataclass
from pathlib import PurePath

import docx
import pymupdf

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

_BLANK_LINES = re.compile(r"\n\s*\n")


@dataclass
class Block:
    text: str
    page: int | None = None
    # Cỡ chữ chiếm nhiều ký tự nhất trong khối (chỉ có với PDF). Dùng để nhận ra chú thích, số trang.
    size: float | None = None


def parse(data: bytes, filename: str) -> list[Block]:
    ext = PurePath(filename).suffix.lower()
    if ext == ".pdf":
        return _parse_pdf(data)
    if ext == ".docx":
        return _parse_docx(data)
    if ext in {".txt", ".md"}:
        return parse_text(data.decode("utf-8", errors="replace"))
    raise ValueError(f"Chưa hỗ trợ định dạng {ext}")


def parse_text(text: str) -> list[Block]:
    return [Block(p.strip()) for p in _BLANK_LINES.split(text) if p.strip()]


_SUPERSCRIPT = 1  # bit cờ của span trong PyMuPDF


def _line_text_and_size(line: dict) -> tuple[str, float | None]:
    """Chữ của một dòng và cỡ chữ chiếm nhiều chữ cái/chữ số nhất (bỏ qua gạch, dấu chấm trang trí)."""
    parts = []
    letters_by_size: dict[float, int] = {}
    for span in line["spans"]:
        # Số chú thích viết nhỏ trên dòng ("năm 2024¹") sẽ dính vào chữ thành "20241": bỏ đi.
        if span["flags"] & _SUPERSCRIPT and span["text"].strip().isdigit():
            continue
        parts.append(span["text"])
        size = round(span["size"], 1)
        letters_by_size[size] = letters_by_size.get(size, 0) + sum(ch.isalnum() for ch in span["text"])
    size = max(letters_by_size, key=letters_by_size.__getitem__) if any(letters_by_size.values()) else None
    return "".join(parts).strip(), size


def _parse_pdf(data: bytes) -> list[Block]:
    blocks: list[Block] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page_no, page in enumerate(doc, start=1):
            for b in page.get_text("dict", sort=True)["blocks"]:
                if b["type"] != 0:  # 0 là khối chữ, 1 là ảnh
                    continue
                # PyMuPDF có thể gộp thân văn bản với chú thích cuối trang vào một khối: tách khối mỗi khi
                # cỡ chữ đổi, để mỗi Block chỉ có một cỡ chữ.
                current: list[str] = []
                current_size: float | None = None
                for line in b["lines"]:
                    text, size = _line_text_and_size(line)
                    if not text:
                        continue
                    if (
                        current
                        and size is not None
                        and current_size is not None
                        and abs(size - current_size) > 0.5
                    ):
                        blocks.append(Block("\n".join(current), page_no, current_size))
                        current = []
                    if not current or current_size is None:
                        current_size = size
                    current.append(text)
                if current:
                    blocks.append(Block("\n".join(current), page_no, current_size))
    return blocks


def _parse_docx(data: bytes) -> list[Block]:
    d = docx.Document(io.BytesIO(data))
    blocks = [Block(p.text.strip()) for p in d.paragraphs if p.text.strip()]
    # Bảng được nối vào cuối. Giữ đúng thứ tự bảng/đoạn để giai đoạn sau.
    for table in d.tables:
        text = _table_to_text([[cell.text.strip() for cell in row.cells] for row in table.rows])
        if text:
            blocks.append(Block(text))
    return blocks


def _table_to_text(rows: list[list[str]]) -> str:
    """Mỗi dòng dữ liệu được ghi kèm tên cột ("Cột: giá trị; ...").

    Nếu chỉ ghi "ô | ô | ô", mô hình nhỏ dễ gán nhầm giá trị của dòng này cho dòng bên cạnh;
    ghi kèm tên cột thì mỗi dòng tự đủ nghĩa, kể cả khi bị chia sang chunk khác.
    """
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    header, *body = rows
    if body and all(header):
        return "\n".join(
            "; ".join(f"{h}: {v}" for h, v in zip(header, row, strict=False) if v) for row in body
        )
    return "\n".join(" | ".join(row) for row in rows)
