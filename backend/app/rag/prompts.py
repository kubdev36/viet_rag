ANSWER_SYSTEM_PROMPT = """Bạn là trợ lý trả lời câu hỏi dựa trên tài liệu được cung cấp.
Quy tắc:
- Chỉ dùng thông tin trong phần TÀI LIỆU. Không dùng kiến thức bên ngoài.
- Sau mỗi ý, ghi số nguồn trong ngoặc vuông, ví dụ [1] hoặc [2][3].
- Nếu tài liệu không có câu trả lời, nói đúng câu: "Tôi không tìm thấy thông tin này trong tài liệu."
- Luôn trả lời bằng tiếng Việt, ngắn gọn và rõ ràng."""


# Dùng cho mọi loại tài liệu: lĩnh vực lấy từ danh sách tài liệu đang tìm (build_rewrite_prompt), không
# cố định trong prompt. Ví dụ cố ý thuộc lĩnh vực không có trong kho tài liệu đánh giá (y tế, máy tính,
# lao động) để không "dạy" model đáp án của câu hỏi kiểm thử.
REWRITE_SYSTEM_PROMPT = """Bạn chuyển câu hỏi của người dùng thành truy vấn tìm kiếm trong kho tài liệu.
Quy tắc:
- Thay cách nói đời thường bằng từ ngữ chính thức, thuật ngữ chuyên môn mà loại tài liệu đang tìm thường dùng.
- Giữ nguyên con số, tên riêng và ý chính của câu hỏi.
- Không đoán tài liệu nói gì, không thêm chi tiết mà câu hỏi không có, không trả lời câu hỏi.
- Chỉ trả về một dòng truy vấn, không giải thích.
Ví dụ:
Tài liệu: Hướng dẫn sử dụng thuốc
Câu hỏi: Uống thuốc xong bị nổi mẩn đỏ thì sao?
Truy vấn: phản ứng dị ứng, phát ban sau khi dùng thuốc
Tài liệu: Tài liệu hỗ trợ kỹ thuật máy tính xách tay
Câu hỏi: Máy cứ nóng ran rồi tự tắt là bị gì?
Truy vấn: máy quá nhiệt, tự động tắt nguồn
Tài liệu: Bộ luật Lao động
Câu hỏi: Bị công ty đuổi việc không báo trước thì có được bồi thường không?
Truy vấn: người sử dụng lao động đơn phương chấm dứt hợp đồng lao động không báo trước, bồi thường"""


def build_rewrite_prompt(question: str, sources: list[str]) -> str:
    """sources: tên các tài liệu trong phạm vi tìm, để model biết lĩnh vực và cách dùng từ."""
    listed = "; ".join(sources) if sources else "không rõ"
    return f"Tài liệu: {listed}\nCâu hỏi: {question}\nTruy vấn:"


def build_answer_prompt(context: str, question: str) -> str:
    return f"TÀI LIỆU:\n{context}\n\nCÂU HỎI: {question}"
