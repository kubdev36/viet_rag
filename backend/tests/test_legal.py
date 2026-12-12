"""Chia chunk văn bản pháp luật theo Chương/Điều/Khoản (app/rag/legal.py). Không cần cơ sở dữ liệu."""

from app.rag import legal
from app.rag.parsing import Block

BODY = 14.0


def law(*body: str, title: tuple[str, ...] = ("LUẬT", "DOANH NGHIỆP")) -> list[Block]:
    """Một văn bản luật nhỏ: phần đầu, rồi các dòng nội dung (mỗi dòng một khối, cỡ chữ thân văn bản)."""
    head = [
        Block("QUỐC HỘI", 1, BODY),
        Block("Luật số: 59/2020/QH14", 1, BODY),
        Block("\n".join(title), 1, 16.0),
    ]
    return head + [Block(line, 1, BODY) for line in body]


ARTICLES = [f"Điều {i}. Tiêu đề {i}\nNội dung {i}." for i in range(1, 6)]


def test_detects_legal_documents_by_article_headings():
    assert legal.is_legal(law(*ARTICLES))
    assert not legal.is_legal(law(*ARTICLES[:3]))


def test_short_articles_become_one_chunk_each_with_context_heading():
    chunks = legal.chunk_legal(law("Chương I", "NHỮNG QUY ĐỊNH CHUNG", *ARTICLES), "luat.pdf")
    articles = [c for c in chunks if c.meta.get("article")]
    assert [c.meta["article"] for c in articles] == ["1", "2", "3", "4", "5"]
    first = articles[0]
    assert first.text == "Điều 1. Tiêu đề 1\nNội dung 1."
    assert (
        first.heading
        == "Luật Doanh nghiệp số 59/2020/QH14 › Chương I. Những quy định chung › Điều 1. Tiêu đề 1"
    )
    assert first.meta["location"] == "Điều 1"
    assert first.search_text.startswith("Luật Doanh nghiệp") and first.search_text.endswith("Nội dung 1.")


def test_preamble_is_kept_separately():
    chunks = legal.chunk_legal(law("Căn cứ Hiến pháp;", *ARTICLES), "luat.pdf")
    assert chunks[0].meta["location"] == "Phần mở đầu"
    assert "Căn cứ Hiến pháp;" in chunks[0].text


def test_long_article_is_split_at_clause_boundaries():
    clause = "x" * 300
    body = ["Điều 1. Dài", *(f"{i}. {clause}" for i in range(1, 6)), *ARTICLES[1:]]
    chunks = [
        c for c in legal.chunk_legal(law(*body), "luat.pdf", max_chars=700) if c.meta.get("article") == "1"
    ]
    assert [c.meta["location"] for c in chunks] == [
        "Điều 1, Khoản 1–2",
        "Điều 1, Khoản 3–4",
        "Điều 1, Khoản 5",
    ]
    assert chunks[0].text.startswith("Điều 1. Dài\n1. ")
    assert chunks[1].text.startswith("3. ")
    # Đoạn giữa Điều vẫn biết mình thuộc Điều nào.
    assert chunks[1].heading.endswith("› Điều 1. Dài › Khoản 3–4")


def test_clause_longer_than_limit_is_split_by_points_and_keeps_heading():
    points = [f"{c}) {'y' * 250}" for c in "abcd"]
    body = ["Điều 1. Dài", "1. Mở đầu khoản:", *points, *ARTICLES[1:]]
    chunks = [
        c for c in legal.chunk_legal(law(*body), "luat.pdf", max_chars=600) if c.meta.get("article") == "1"
    ]
    assert len(chunks) > 1
    assert chunks[0].text.startswith("Điều 1. Dài\n1. Mở đầu khoản:\na) ")
    assert all(c.meta["location"] == "Điều 1, Khoản 1" for c in chunks)


def test_wrapped_titles_and_lines_are_joined():
    body = [
        "Chương XIII",
        "CHẾ ĐỘ SỬ DỤNG ĐẤT",
        "Điều 1. Trách nhiệm trong hoạt động",
        "bán hàng không tại địa điểm giao dịch thường xuyên",
        "1. Nội dung khoản một bị",
        "ngắt dòng giữa chừng.",
        *ARTICLES[1:],
    ]
    first = next(c for c in legal.chunk_legal(law(*body), "luat.pdf") if c.meta.get("article") == "1")
    assert (
        first.meta["article_title"]
        == "Trách nhiệm trong hoạt động bán hàng không tại địa điểm giao dịch thường xuyên"
    )
    assert first.meta["chapter"] == "Chương XIII. Chế độ sử dụng đất"
    assert "1. Nội dung khoản một bị ngắt dòng giữa chừng." in first.text


def test_quoted_older_article_numbers_are_not_new_articles():
    # Văn bản sửa đổi trích lại "Điều 2. …" của luật khác sau Điều 5: không được coi là Điều mới.
    chunks = legal.chunk_legal(law(*ARTICLES, "Điều 2. Trích dẫn từ luật khác"), "luat.pdf")
    assert [c.meta["article"] for c in chunks if c.meta.get("article")] == ["1", "2", "3", "4", "5"]
    assert "Điều 2. Trích dẫn từ luật khác" in chunks[-1].text


def test_footnotes_page_numbers_and_gazette_headers_are_removed():
    blocks = law(*ARTICLES)
    blocks.insert(4, Block("12 Khoản này được sửa đổi bởi Luật số 43/2024/QH15.", 1, 12.0))  # chú thích
    blocks.insert(5, Block("CÔNG BÁO/Số 865 + 866/Ngày 30-7-2023 49", 1, BODY))
    blocks.insert(6, Block("37", 1, BODY))
    text = "\n".join(c.text for c in legal.chunk_legal(blocks, "luat.pdf"))
    assert "sửa đổi bởi" not in text
    assert "CÔNG BÁO" not in text
    assert "\n37" not in text


def test_title_falls_back_to_filename():
    chunks = legal.chunk_legal(law(*ARTICLES, title=("NGHỊ ĐỊNH",)), "nghi-dinh-01.pdf")
    assert chunks[-1].meta["law"] == "nghi-dinh-01 số 59/2020/QH14"


def test_article_numbers_in_query():
    assert legal.article_numbers_in("Điều 120 Luật Doanh nghiệp quy định gì?") == ["120"]
    assert legal.article_numbers_in("so sánh điều 5a và Điều 7") == ["5a", "7"]
    assert legal.article_numbers_in("Thời hạn góp vốn là bao lâu?") == []
