# models.py
from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class UploadResponse(BaseModel):
    message: str
    username: str
    filename: str
    s3_key: str

class ImageResponse(BaseModel):
    username: str
    filename: str
    presigned_url: str
    stored_at: datetime
    expires_in_seconds: int = 3600

class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None