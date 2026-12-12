from pathlib import Path


class LocalStorage:
    """Lưu file trên ổ đĩa. Mặc định khi chạy ngoài Docker."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def ensure_ready(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        # Khoá do hệ thống tạo ra, nhưng vẫn chặn trường hợp khoá trỏ ra ngoài thư mục gốc.
        if not path.is_relative_to(self._root.resolve()):
            raise ValueError(f"Khoá không hợp lệ: {key}")
        return path
