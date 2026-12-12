from typing import Protocol


class Storage(Protocol):
    """Nơi lưu file gốc của tài liệu. Khoá (key) có dạng "<kb_id>/<document_id>.<đuôi file>"."""

    def ensure_ready(self) -> None:
        """Chuẩn bị nơi lưu (tạo thư mục hoặc bucket). Gọi một lần khi khởi động."""
        ...

    def save(self, key: str, data: bytes) -> None: ...

    def load(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None:
        """Xoá file; không báo lỗi nếu file không tồn tại."""
        ...
