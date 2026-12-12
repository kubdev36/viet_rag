"""Tách từ tiếng Việt cho BM25 (app/rag/keywords.py). Không cần cơ sở dữ liệu."""

import unicodedata

import pytest

from app.rag import keywords


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Hoà bình", "hòa bình"),
        ("thuỷ lợi", "thủy lợi"),
        ("quý khách", "quý khách"),  # "qu" là phụ âm đầu, dấu đã đúng chỗ
        ("hoàn thành", "hoàn thành"),  # dấu ở cuối âm tiết mới cần sửa
        ("CỘNG HOÀ", "cộng hòa"),
    ],
)
def test_normalize_lowercases_and_unifies_tone_placement(raw, expected):
    assert keywords.normalize(raw) == expected


def test_normalize_composes_decomposed_unicode():
    decomposed = unicodedata.normalize("NFD", "Điều lệ")
    assert keywords.normalize(decomposed) == "điều lệ"


def test_syllable_tokens_drop_punctuation_and_leading_zeros():
    assert keywords.tokenize("Trong 03 ngày, kể từ ngày 01/7/2024.", "syllable") == [
        "trong",
        "3",
        "ngày",
        "kể",
        "từ",
        "ngày",
        "1",
        "7",
        "2024",
    ]


def test_word_tokens_join_compound_words():
    tokens = keywords.tokenize("Doanh nghiệp tư nhân phải đăng ký kinh doanh.", "word")
    assert "doanh_nghiệp" in tokens
    assert "." not in tokens


def test_both_keeps_compound_and_its_syllables():
    tokens = keywords.tokenize("doanh nghiệp", "both")
    assert tokens == ["doanh_nghiệp", "doanh", "nghiệp"]


def test_query_terms_drop_question_words():
    terms = keywords.query_terms("Công ty cổ phần cần ít nhất bao nhiêu cổ đông?", "both")
    assert "bao_nhiêu" not in terms and "bao" not in terms and "nhiêu" not in terms
    assert "cổ_đông" in terms
    assert len(terms) == len(set(terms))


def test_query_terms_fall_back_when_only_stopwords():
    assert keywords.query_terms("là gì?", "syllable") == ["là", "gì"]


def test_tsvector_keeps_positions_and_escapes_quotes():
    assert keywords.to_tsvector(["a", "b'c", "a"]) == "'a':1,3 'b''c':2"


def test_index_fields_counts_tokens():
    fields = keywords.index_fields("Ngày 15 tháng 3", "syllable")
    assert fields == {"search_tokens": "'ngày':1 '15':2 'tháng':3 '3':4", "n_tokens": 4}
