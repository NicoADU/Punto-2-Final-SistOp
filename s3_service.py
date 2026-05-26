# s3_service.py
import boto3
from botocore.exceptions import ClientError
from fastapi import HTTPException
from datetime import datetime
from typing import Optional

class S3Service:
    ALLOWED_CONTENT_TYPES = {"image/png", "image/jpeg"}
    ALLOWED_EXTENSIONS   = {".png", ".jpg", ".jpeg"}

    def __init__(self, bucket_name: str, region: str = "us-east-1"):
        self.bucket_name = bucket_name
        self.client = boto3.client("s3", region_name=region)

    # ── helpers ────────────────────────────────────────────────────────────────

    def _key(self, username: str, filename: str) -> str:
        """Build the S3 object key: <username>/<filename>"""
        return f"{username}/{filename}"

    def validate_image(self, filename: str, content_type: str) -> None:
        """Raise HTTP 415 if the file is not an allowed image format."""
        import os
        ext = os.path.splitext(filename)[1].lower()
        if ext not in self.ALLOWED_EXTENSIONS or content_type not in self.ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported media type '{content_type}'. "
                       f"Only PNG and JPG/JPEG are accepted.",
            )

    # ── upload ─────────────────────────────────────────────────────────────────

    def upload_image(self, username: str, filename: str,
                     file_bytes: bytes, content_type: str) -> str:
        """Upload image bytes to S3 and return the object key."""
        key = self._key(username, filename)
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=file_bytes,
            ContentType=content_type,
        )
        return key

    # ── download / presign ────────────────────────────────────────────────────

    def get_image_metadata(self, username: str, filename: str) -> dict:
        """
        Return the head-object metadata dict.
        Raises HTTP 404 with a descriptive message if user or image is missing.
        """
        key = self._key(username, filename)
        try:
            return self.client.head_object(Bucket=self.bucket_name, Key=key)
        except ClientError as exc:
            code = exc.response["Error"]["Code"]
            if code in ("404", "NoSuchKey"):
                # Distinguish between missing user prefix and missing image
                if not self._user_exists(username):
                    raise HTTPException(
                        status_code=404,
                        detail=f"User '{username}' does not exist in the bucket.",
                    )
                raise HTTPException(
                    status_code=404,
                    detail=f"Image '{filename}' not found for user '{username}'.",
                )
            raise HTTPException(status_code=500, detail=str(exc))

    def _user_exists(self, username: str) -> bool:
        """Check whether any objects exist under the user's prefix."""
        resp = self.client.list_objects_v2(
            Bucket=self.bucket_name,
            Prefix=f"{username}/",
            MaxKeys=1,
        )
        return resp.get("KeyCount", 0) > 0

    def generate_presigned_url(self, username: str, filename: str,
                                expires_in: int = 3600) -> str:
        """Generate a pre-signed GET URL valid for *expires_in* seconds."""
        key = self._key(username, filename)
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": key},
            ExpiresIn=expires_in,
        )

    def get_stored_at(self, metadata: dict) -> datetime:
        """Extract the LastModified timestamp from head-object metadata."""
        return metadata["LastModified"]  # already a timezone-aware datetime