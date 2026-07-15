"""Original-document storage — local filesystem (default) or S3/MinIO."""

from __future__ import annotations

import abc
from pathlib import Path

from src.core.config import settings
from src.core.exceptions import AppException
from src.core.logging import get_logger

logger = get_logger(__name__)


class Storage(abc.ABC):
    @abc.abstractmethod
    def save(self, key: str, data: bytes) -> str: ...

    @abc.abstractmethod
    def load(self, key: str) -> bytes: ...

    @abc.abstractmethod
    def delete(self, key: str) -> None: ...


class LocalStorage(Storage):
    def __init__(self, base_dir: str | None = None) -> None:
        self.base = Path(base_dir or settings.storage_dir)
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.base / key).resolve()
        if not str(path).startswith(str(self.base.resolve())):
            raise AppException("Invalid storage key.")
        return path

    def save(self, key: str, data: bytes) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.exists():
            path.unlink()


class S3Storage(Storage):
    def __init__(self) -> None:
        try:
            import boto3
        except ImportError as exc:  # pragma: no cover
            raise AppException("boto3 is not installed for S3 storage.") from exc
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
        )
        self._bucket = settings.s3_bucket
        try:
            existing = {b["Name"] for b in self._client.list_buckets().get("Buckets", [])}
            if self._bucket not in existing:
                self._client.create_bucket(Bucket=self._bucket)
        except Exception:  # noqa: BLE001
            logger.warning("Could not verify S3 bucket", exc_info=True)

    def save(self, key: str, data: bytes) -> str:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
        return key

    def load(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)


_instance: Storage | None = None


def get_storage() -> Storage:
    global _instance
    if _instance is None:
        _instance = S3Storage() if settings.storage_backend == "s3" else LocalStorage()
    return _instance


def reset_storage() -> None:
    global _instance
    _instance = None
