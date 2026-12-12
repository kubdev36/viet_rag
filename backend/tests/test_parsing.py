import io

import docx
import pymupdf
import pytest

from app.rag.parsing import parse


def test_parse_txt_from_bytes():
    blocks = parse("Đoạn một.\n\nĐoạn hai.".encode(), "ghi-chu.txt")
    assert [b.text for b in blocks] == ["Đoạn một.", "Đoạn hai."]


def test_parse_docx_paragraphs_and_tables():
    d = docx.Document()
    d.add_paragraph("Điều 1. Phạm vi điều chỉnh")
    table = d.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Hạng mục"
    table.rows[0].cells[1].text = "Giá trị"
    buf = io.BytesIO()
    d.save(buf)

    blocks = parse(buf.getvalue(), "quy-che.DOCX")
    # Bảng chỉ có dòng tiêu đề: giữ nguyên dạng "ô | ô".
    assert [b.text for b in blocks] == ["Điều 1. Phạm vi điều chỉnh", "Hạng mục | Giá trị"]


def test_parse_docx_table_rows_carry_column_names():
    d = docx.Document()
    table = d.add_table(rows=3, cols=3)
    for r, values in enumerate(
        [
            ("Loại phụ cấp", "Mức", "Điều kiện"),
            ("Điện thoại", "300.000", "Nhân viên kinh doanh"),
            ("Gửi xe", "200.000", ""),
        ]
    ):
        for c, v in enumerate(values):
            table.rows[r].cells[c].text = v
    buf = io.BytesIO()
    d.save(buf)

    [block] = parse(buf.getvalue(), "phu-cap.docx")
    assert block.text == (
        "Loại phụ cấp: Điện thoại; Mức: 300.000; Điều kiện: Nhân viên kinh doanh\n"
        "Loại phụ cấp: Gửi xe; Mức: 200.000"
    )


def test_parse_pdf_keeps_page_numbers():
    pdf = pymupdf.open()
    for text in ["Trang mot", "Trang hai"]:
        pdf.new_page().insert_text((72, 72), text)
    data = pdf.tobytes()

    blocks = parse(data, "tai-lieu.pdf")
    assert [(b.text, b.page) for b in blocks] == [("Trang mot", 1), ("Trang hai", 2)]


def test_parse_rejects_unsupported_extension():
    with pytest.raises(ValueError):
        parse(b"x", "anh.png")
