import asyncio

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config.settings import settings
from app.core.exceptions import ProviderError
from app.features.storage.base import ObjectStorage


class S3ObjectStorage(ObjectStorage):
    """S3-compatible storage, configured by default for Filebase."""

    def __init__(self) -> None:
        if not settings.s3_bucket:
            raise ProviderError("S3_BUCKET must be configured for S3 storage")
        if not settings.s3_access_key_id or not settings.s3_secret_access_key:
            raise ProviderError("S3 access key and secret must be configured")
        self.bucket = settings.s3_bucket
        self.client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path" if settings.s3_force_path_style else "auto"},
            ),
        )

    async def upload_bytes(self, path: str, content: bytes, content_type: str | None = None) -> str:
        extra_args = {"ContentType": content_type} if content_type else None
        try:
            await asyncio.to_thread(
                self.client.put_object,
                Bucket=self.bucket,
                Key=path,
                Body=content,
                **({"ContentType": extra_args["ContentType"]} if extra_args else {}),
            )
        except ClientError as exc:
            raise ProviderError("Unable to upload file to object storage") from exc
        return path

    async def download_bytes(self, path: str) -> bytes:
        try:
            response = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=path)
            body = response["Body"]
            return await asyncio.to_thread(body.read)
        except ClientError as exc:
            raise ProviderError("Unable to download file from object storage") from exc

    async def delete(self, path: str) -> None:
        if not path:
            return
        try:
            await asyncio.to_thread(self.client.delete_object, Bucket=self.bucket, Key=path)
        except ClientError:
            return

    async def upload_text(self, path: str, content: str) -> str:
        return await self.upload_bytes(path, content.encode("utf-8"), "text/plain; charset=utf-8")

    async def download_text(self, path: str) -> str:
        return (await self.download_bytes(path)).decode("utf-8")
