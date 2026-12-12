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


def _parse_pdf(data: bytes) -> list[Block]:
    blocks: list[Block] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page_no, page in enumerate(doc, start=1):
            # Mỗi phần tử: (x0, y0, x1, y1, text, block_no, block_type); block_type 0 là chữ.
            for b in page.get_text("blocks", sort=True):
                if b[6] == 0 and b[4].strip():
                    blocks.append(Block(b[4].strip(), page_no))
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
