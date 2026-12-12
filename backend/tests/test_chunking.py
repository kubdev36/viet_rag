from app.rag.chunking import chunk_blocks
from app.rag.parsing import Block, parse_text


def test_empty_input_gives_no_chunks():
    assert chunk_blocks([]) == []
    assert chunk_blocks([Block("   \n  ")]) == []


def test_short_blocks_are_merged_into_one_chunk():
    chunks = chunk_blocks([Block("Đoạn một."), Block("Đoạn hai.")], max_chars=100)
    assert len(chunks) == 1
    assert chunks[0].text == "Đoạn một.\nĐoạn hai."


def test_no_chunk_exceeds_max_chars():
    long_paragraph = " ".join(f"Câu thứ {i} nói về quyền và nghĩa vụ của người lao động." for i in range(200))
    blocks = [Block(long_paragraph, page=1), Block("x" * 5000, page=2), Block("Đoạn ngắn cuối.", page=3)]
    chunks = chunk_blocks(blocks, max_chars=300, overlap_chars=50)
    assert chunks
    assert all(len(c.text) <= 300 for c in chunks)


def test_no_text_is_lost():
    words = [f"từ{i}" for i in range(1000)]
    chunks = chunk_blocks([Block(" ".join(words))], max_chars=200, overlap_chars=0)
    joined = " ".join(c.text for c in chunks).split()
    assert joined == words


def test_overlap_repeats_tail_of_previous_chunk():
    blocks = [Block("a" * 90 + " đuôi chunk trước"), Block("b" * 90)]
    chunks = chunk_blocks(blocks, max_chars=120, overlap_chars=20)
    assert len(chunks) == 2
    # Đuôi 20 ký tự là "aaa đuôi chunk trước", cắt tới đầu từ đầu tiên.
    assert chunks[1].text.startswith("đuôi chunk trước\n")


def test_page_of_first_piece_is_kept():
    chunks = chunk_blocks([Block("x" * 80, page=3), Block("y" * 80, page=4)], max_chars=100, overlap_chars=0)
    assert [c.page for c in chunks] == [3, 4]


def test_parse_text_splits_on_blank_lines():
    blocks = parse_text("Điều 1. Phạm vi\n\nĐiều 2. Đối tượng\n   \nĐiều 3. Giải thích")
    assert [b.text for b in blocks] == ["Điều 1. Phạm vi", "Điều 2. Đối tượng", "Điều 3. Giải thích"]
