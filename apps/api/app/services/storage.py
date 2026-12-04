"""S3-compatible object storage (Cloudflare R2, AWS S3, MinIO). Credentials come from env only."""

import asyncio
from typing import Protocol

import boto3
from botocore.config import Config

from app.core.config import get_settings


class StorageNotConfiguredError(RuntimeError):
    pass


class Storage(Protocol):
    def presign_post(
        self, key: str, content_type: str, max_bytes: int, expires: int = 600
    ) -> dict: ...
    async def get(self, key: str) -> bytes: ...
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def delete(self, key: str) -> None: ...
    def public_url(self, key: str) -> str: ...
    async def size(self, key: str) -> int | None: ...
    def presign_private_post(
        self, key: str, content_type: str, max_bytes: int, expires: int = 900
    ) -> dict: ...
    def private_get_url(self, key: str, expires: int = 600) -> str: ...
    async def private_size(self, key: str) -> int | None: ...
    async def private_delete(self, key: str) -> None: ...


class S3Storage:
    def __init__(self) -> None:
        s = get_settings()
        if not (s.s3_bucket and s.s3_access_key and s.s3_secret_key):
            raise StorageNotConfiguredError("Object storage is not configured")
        self.bucket = s.s3_bucket
        self.private_bucket = s.s3_private_bucket or s.s3_bucket
        self.cdn = s.media_cdn_url.rstrip("/")
        self.endpoint = s.s3_endpoint.rstrip("/")
        self.client = boto3.client(
            "s3",
            endpoint_url=s.s3_endpoint or None,
            aws_access_key_id=s.s3_access_key,
            aws_secret_access_key=s.s3_secret_key,
            region_name=s.s3_region,
            config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
        )

    def presign_post(self, key: str, content_type: str, max_bytes: int, expires: int = 600) -> dict:
        """Presigned POST: S3 itself enforces the exact key, content type and size ceiling."""
        return self.client.generate_presigned_post(
            self.bucket,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[
                {"Content-Type": content_type},
                ["content-length-range", 1, max_bytes],
            ],
            ExpiresIn=expires,
        )

    async def get(self, key: str) -> bytes:
        obj = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=key)
        return await asyncio.to_thread(obj["Body"].read)

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self.client.put_object,
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            CacheControl="public, max-age=31536000, immutable",
        )

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=key)

    async def size(self, key: str) -> int | None:
        try:
            head = await asyncio.to_thread(self.client.head_object, Bucket=self.bucket, Key=key)
        except self.client.exceptions.ClientError:
            return None
        return int(head["ContentLength"])

    def presign_private_post(
        self, key: str, content_type: str, max_bytes: int, expires: int = 900
    ) -> dict:
        return self.client.generate_presigned_post(
            self.private_bucket,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[{"Content-Type": content_type}, ["content-length-range", 1, max_bytes]],
            ExpiresIn=expires,
        )

    def private_get_url(self, key: str, expires: int = 600) -> str:
        """Signed, expiring link to a private object (class videos)."""
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.private_bucket, "Key": key},
            ExpiresIn=expires,
        )

    async def private_size(self, key: str) -> int | None:
        try:
            head = await asyncio.to_thread(
                self.client.head_object, Bucket=self.private_bucket, Key=key
            )
        except self.client.exceptions.ClientError:
            return None
        return int(head["ContentLength"])

    async def private_delete(self, key: str) -> None:
        await asyncio.to_thread(self.client.delete_object, Bucket=self.private_bucket, Key=key)

    def public_url(self, key: str) -> str:
        base = self.cdn or f"{self.endpoint}/{self.bucket}"
        return f"{base}/{key}"


def get_storage() -> Storage:
    """FastAPI dependency; overridden in tests."""
    return S3Storage()
