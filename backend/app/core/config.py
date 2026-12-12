"""Cấu hình ứng dụng, đọc từ biến môi trường hoặc file .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://vietrag:vietrag@localhost:5433/vietrag"
    cors_origins: list[str] = ["http://localhost:5173"]
    log_level: str = "INFO"

    # Lưu file gốc: "local" (ổ đĩa) hoặc "s3" (SeaweedFS, MinIO, AWS S3…)
    storage_backend: Literal["local", "s3"] = "local"
    upload_dir: Path = Path("./data/uploads")
    s3_endpoint_url: str | None = None  # None = AWS S3 thật
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str = "vietrag"
    s3_region: str = "us-east-1"

    # LLM và embedding (Ollama)
    ollama_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b"
    embed_model: str = "bge-m3"
    # Số chiều vector được cố định trong migration; đổi model embedding khác số chiều thì cần migration mới.
    embed_dim: int = 1024
    # Ollama có thể mặc định ngữ cảnh ngắn: phải đặt rõ, nếu không đoạn tài liệu bị cắt mà không báo lỗi.
    num_ctx: int = 8192
    # GPU nhỏ (6 GB) không chứa nổi cả LLM lẫn model embedding: cho embedding chạy CPU.
    embed_on_cpu: bool = True
    keep_alive: str = "30m"
    llm_timeout_seconds: float = 300.0

    # Chia chunk
    chunk_max_chars: int = 1200
    chunk_overlap_chars: int = 150
    embed_batch_size: int = 16

    # Worker xử lý tài liệu (app/worker.py)
    worker_poll_seconds: float = 1.0
    # Quá thời gian này không thấy heartbeat thì coi như worker đã chết, trả việc lại hàng đợi.
    # Heartbeat chạy ở luồng riêng mỗi lease/4 giây, nên không phụ thuộc thời gian một lô embedding.
    worker_lease_seconds: int = 60
    worker_max_attempts: int = 3
    # Chờ trước lần thử lại thứ n: retry_base * 2^(n-1) giây.
    worker_retry_base_seconds: int = 15


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
