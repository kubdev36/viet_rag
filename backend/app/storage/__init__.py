"""Lưu file gốc của tài liệu. Chọn nơi lưu bằng biến STORAGE_BACKEND=local|s3."""

from functools import lru_cache
from pathlib import PurePath

from app.core.config import settings
from app.models import Document
from app.storage.base import Storage
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage

__all__ = ["Storage", "get_storage", "object_key"]


@lru_cache
def get_storage() -> Storage:
    if settings.storage_backend == "s3":
        return S3Storage(
            bucket=settings.s3_bucket,
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region=settings.s3_region,
        )
    return LocalStorage(settings.upload_dir)


def object_key(doc: Document) -> str:
    """Khoá lưu file: gom theo bộ tài liệu, tên là id tài liệu để tránh trùng và ký tự lạ."""
    return f"{doc.kb_id}/{doc.id}{PurePath(doc.filename).suffix.lower()}"
