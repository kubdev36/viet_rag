"""Tách từ tiếng Việt cho tìm kiếm theo từ khóa (BM25).

Cùng một hàm `tokenize` được dùng khi lập chỉ mục chunk và khi xử lý câu hỏi, nên hai phía luôn khớp nhau.

Chuẩn hoá trước khi tách:
- Unicode NFC (PDF có thể chứa chữ tổ hợp: "ọ" = "o" + dấu nặng rời).
- Chữ thường.
- Bỏ dấu kiểu cũ/mới: "hoà"/"hòa", "thuỷ"/"thủy" được đưa về cùng một dạng.
- Số bỏ số 0 ở đầu: văn bản luật viết "03 ngày", người hỏi gõ "3 ngày".

Ba cách tách (settings.keyword_tokenizer), chọn bằng bộ đánh giá:
- "syllable": từng âm tiết ("doanh", "nghiệp").
- "word": từ ghép theo pyvi ("doanh_nghiệp").
- "both": cả từ ghép lẫn các âm tiết của nó, để câu hỏi tách từ sai vẫn còn khớp theo âm tiết.
"""

import re
import unicodedata
from functools import lru_cache
from typing import Literal

Tokenizer = Literal["syllable", "word", "both"]

# Giới hạn của kiểu tsvector trong PostgreSQL.
_MAX_POSITION = 16383
_MAX_LEXEME_BYTES = 2046

_WORD = re.compile(r"\w+")
_DIGITS = re.compile(r"\d+")

# Dấu đặt trên âm chính ("hòa", "thủy") thay cho kiểu cũ ("hoà", "thuỷ"). Chỉ sửa ở cuối âm tiết:
# "hoàn", "toán" đặt dấu như nhau ở cả hai kiểu. Không sửa "uý" sau "q" vì "quý" vốn đã đúng.
_TONE_FIXES = [
    (re.compile(old + r"(?!\w)"), new)
    for old, new in [
        ("oà", "òa"),
        ("oá", "óa"),
        ("oả", "ỏa"),
        ("oã", "õa"),
        ("oạ", "ọa"),
        ("oè", "òe"),
        ("oé", "óe"),
        ("oẻ", "ỏe"),
        ("oẽ", "õe"),
        ("oẹ", "ọe"),
        ("(?<!q)uỳ", "ùy"),
        ("(?<!q)uý", "úy"),
        ("(?<!q)uỷ", "ủy"),
        ("(?<!q)uỹ", "ũy"),
        ("(?<!q)uỵ", "ụy"),
    ]
]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    for pattern, new in _TONE_FIXES:
        text = pattern.sub(new, text)
    return text


@lru_cache(maxsize=1)
def _vi_tokenizer():
    # Nạp mô hình pyvi khi cần (mất khoảng 1 giây), không làm chậm lúc khởi động.
    from pyvi import ViTokenizer

    return ViTokenizer


def _clean(token: str) -> str | None:
    token = token.strip("_")
    if not token:
        return None
    return _DIGITS.sub(lambda m: str(int(m.group())), token)


def tokenize(text: str, mode: Tokenizer = "word") -> list[str]:
    text = normalize(text)
    if mode == "syllable":
        raw = _WORD.findall(text)
        return [t for t in (_clean(r) for r in raw) if t]

    out: list[str] = []
    for chunk in _vi_tokenizer().tokenize(text).split():
        for piece in _WORD.findall(chunk):  # pyvi có thể dính dấu câu vào từ
            token = _clean(piece)
            if not token:
                continue
            out.append(token)
            if mode == "both" and "_" in token:
                out.extend(s for s in token.split("_") if s)
    return out


def _quote(lexeme: str) -> str:
    return "'" + lexeme.replace("\\", "\\\\").replace("'", "''") + "'"


def to_tsvector(tokens: list[str]) -> str:
    """Chuỗi tsvector có vị trí, để PostgreSQL đếm được số lần xuất hiện (tf) của mỗi từ."""
    positions: dict[str, list[int]] = {}
    for i, token in enumerate(tokens, start=1):
        if len(token.encode()) > _MAX_LEXEME_BYTES:
            continue
        positions.setdefault(token, []).append(min(i, _MAX_POSITION))
    return " ".join(f"{_quote(t)}:{','.join(map(str, p))}" for t, p in positions.items())


def to_tsquery(terms: list[str]) -> str:
    """Truy vấn OR: chunk chứa ít nhất một từ của câu hỏi là ứng viên; BM25 xếp hạng sau."""
    return " | ".join(_quote(t) for t in terms)


def index_fields(text: str, mode: Tokenizer) -> dict:
    """Giá trị các cột search_tokens và n_tokens của một chunk."""
    tokens = tokenize(text, mode)
    return {"search_tokens": to_tsvector(tokens), "n_tokens": len(tokens)}


# Từ để hỏi, đại từ và hư từ hay gặp trong câu hỏi nhưng không mang nội dung cần tìm. Chỉ bỏ ở phía câu
# hỏi: trong văn bản, BM25 đã tự giảm trọng số từ phổ biến. Cần bỏ vì một từ như "gì" gần như không có
# trong văn bản luật, nên BM25 coi là từ hiếm và cho điểm rất cao cho chunk tình cờ chứa nó.
_STOPWORDS_TEXT = """
    gì cái_gì nào sao tại_sao vì_sao thế_nào như_thế_nào ra_sao bao_nhiêu bao_lâu bao_giờ khi_nào lúc_nào
    mấy ai đâu ở_đâu không chưa có phải là thì mà và với của cho các những một được bị về như nhỉ nhé ạ
    vậy đó này kia ấy hay hoặc nếu rồi đã đang sẽ cũng lại ra vào tôi mình bạn ta chúng_tôi họ em anh chị
    muốn cần nên hãy xin cho_biết hỏi theo trong
"""
_QUERY_STOPWORDS = frozenset(_STOPWORDS_TEXT.split())


def query_terms(text: str, mode: Tokenizer = "word") -> list[str]:
    """Từ khóa của câu hỏi, không trùng lặp, đã bỏ từ để hỏi và hư từ."""
    tokens = tokenize(text, mode)
    # Ở chế độ "both", bỏ luôn âm tiết của từ ghép là hư từ ("bao_nhiêu" kéo theo "bao", "nhiêu").
    dropped = {s for t in tokens if t in _QUERY_STOPWORDS for s in t.split("_")}
    terms = [t for t in tokens if t not in _QUERY_STOPWORDS and t not in dropped]
    # Câu hỏi toàn hư từ: vẫn tìm theo những gì có, còn hơn không trả về gì.
    return list(dict.fromkeys(terms or tokens))
