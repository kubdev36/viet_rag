"""Cùng một bộ test chạy cho cả hai bản cài đặt Storage: hai bản phải cư xử giống nhau."""

from collections.abc import Iterator

import boto3
import pytest
from moto import mock_aws

from app.storage.base import Storage
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage


@pytest.fixture(params=["local", "s3"])
def storage(request: pytest.FixtureRequest, tmp_path) -> Iterator[Storage]:
    if request.param == "local":
        s = LocalStorage(tmp_path / "uploads")
        s.ensure_ready()
        yield s
        return
    with mock_aws():
        s = S3Storage(
            bucket="test-bucket", endpoint_url=None, access_key="k", secret_key="s", region="us-east-1"
        )
        s.ensure_ready()
        yield s


def test_save_then_load_returns_same_bytes(storage: Storage):
    data = "Điều 1. Nội dung tiếng Việt".encode() + bytes(range(256))
    storage.save("kb/doc.pdf", data)
    assert storage.load("kb/doc.pdf") == data


def test_save_overwrites(storage: Storage):
    storage.save("kb/doc.txt", b"cu")
    storage.save("kb/doc.txt", b"moi")
    assert storage.load("kb/doc.txt") == b"moi"


def test_delete_removes_file_and_tolerates_missing(storage: Storage):
    storage.save("kb/doc.txt", b"x")
    storage.delete("kb/doc.txt")
    storage.delete("kb/doc.txt")  # xoá lần hai không lỗi
    with pytest.raises(Exception):  # noqa: B017  (mỗi bản cài đặt báo lỗi riêng khi thiếu file)
        storage.load("kb/doc.txt")


def test_ensure_ready_is_idempotent(storage: Storage):
    storage.ensure_ready()
    storage.ensure_ready()


@mock_aws
def test_s3_ensure_ready_creates_missing_bucket():
    S3Storage(
        bucket="new-bucket", endpoint_url=None, access_key="k", secret_key="s", region="us-east-1"
    ).ensure_ready()
    names = [b["Name"] for b in boto3.client("s3", region_name="us-east-1").list_buckets()["Buckets"]]
    assert "new-bucket" in names


def test_local_rejects_key_outside_root(tmp_path):
    s = LocalStorage(tmp_path / "uploads")
    s.ensure_ready()
    with pytest.raises(ValueError):
        s.save("../escape.txt", b"x")
