from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config.settings import settings


def _s3_client() -> Any:
    import boto3

    return boto3.client(
        "s3",
        region_name=settings.AWS_REGION,
        endpoint_url=settings.AWS_ENDPOINT_URL,
    )


def store_uploaded_file(local_path: Path, key: str) -> str:
    if settings.UPLOAD_STORAGE.lower() != "s3":
        return str(local_path)
    if not settings.S3_BUCKET:
        raise ValueError("S3_BUCKET must be configured when UPLOAD_STORAGE=s3")
    _s3_client().upload_file(str(local_path), settings.S3_BUCKET, key)
    return f"s3://{settings.S3_BUCKET}/{key}"


def delete_stored_file(path: str) -> None:
    if path.startswith("s3://"):
        parsed = urlparse(path)
        if not settings.S3_BUCKET or parsed.netloc != settings.S3_BUCKET:
            raise ValueError("Document storage bucket does not match configuration")
        _s3_client().delete_object(Bucket=parsed.netloc, Key=parsed.path.lstrip("/"))
        return
    local_path = Path(path)
    if local_path.exists():
        local_path.unlink()


def open_stored_file(path: str) -> tuple[Any, int | None]:
    if not path.startswith("s3://"):
        raise ValueError("The requested file is not stored in S3")
    parsed = urlparse(path)
    if not settings.S3_BUCKET or parsed.netloc != settings.S3_BUCKET:
        raise ValueError("Document storage bucket does not match configuration")
    result = _s3_client().get_object(
        Bucket=parsed.netloc,
        Key=parsed.path.lstrip("/"),
    )
    return result["Body"], result.get("ContentLength")
