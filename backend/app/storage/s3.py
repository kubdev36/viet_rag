import logging
import time

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

log = logging.getLogger(__name__)

_MISSING_BUCKET_CODES = {"404", "NoSuchBucket", "NotFound"}


class S3Storage:
    """Lưu file trên kho tương thích S3 (SeaweedFS, MinIO, AWS S3, Cloudflare R2…)."""

    def __init__(
        self,
        *,
        bucket: str,
        endpoint_url: str | None,
        access_key: str | None,
        secret_key: str | None,
        region: str,
    ) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            config=Config(
                # Kho tự host thường không hỗ trợ dạng <bucket>.<host>, nên dùng <host>/<bucket>.
                s3={"addressing_style": "path"},
                # boto3 mới tự thêm checksum vào mọi request; nhiều kho tương thích S3 chưa hiểu.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )

    def ensure_ready(self, attempts: int = 15, delay_seconds: float = 2.0) -> None:
        # Kho S3 có thể khởi động chậm hơn backend: thử lại vài lần trước khi báo lỗi.
        for attempt in range(1, attempts + 1):
            try:
                self._ensure_bucket()
                return
            except (BotoCoreError, ClientError) as e:
                if attempt == attempts:
                    raise
                log.warning("Kho S3 chưa sẵn sàng (lần %d/%d): %s", attempt, attempts, e)
                time.sleep(delay_seconds)

    def _ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") not in _MISSING_BUCKET_CODES:
                raise
            self._client.create_bucket(Bucket=self._bucket)
            log.info("Đã tạo bucket %s", self._bucket)

    def save(self, key: str, data: bytes) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data)

    def load(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)
