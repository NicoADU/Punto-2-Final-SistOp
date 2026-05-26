# main.py
import os
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import JSONResponse

from s3_service import S3Service
from models import UploadResponse, ImageResponse, ErrorResponse

BUCKET_NAME = os.environ["S3_BUCKET_NAME"]          # set in environment
AWS_REGION  = os.environ.get("AWS_REGION", "us-east-1")
PRESIGN_TTL = int(os.environ.get("PRESIGN_TTL_SECONDS", 3600))

app        = FastAPI(title="Image Storage API")
s3_service = S3Service(bucket_name=BUCKET_NAME, region=AWS_REGION)


# ── POST /images ───────────────────────────────────────────────────────────────

@app.post("/images", response_model=UploadResponse, status_code=201)
async def upload_image(
    username: str      = Form(..., description="Owner of the image"),
    file:     UploadFile = File(..., description="PNG or JPG/JPEG image"),
):
    # 1. Validate format (raises 415 on failure)
    s3_service.validate_image(file.filename, file.content_type)

    # 2. Read bytes and upload
    file_bytes = await file.read()
    key = s3_service.upload_image(username, file.filename, file_bytes, file.content_type)

    return UploadResponse(
        message="Image uploaded successfully.",
        username=username,
        filename=file.filename,
        s3_key=key,
    )


# ── GET /images ────────────────────────────────────────────────────────────────

@app.get("/images", response_model=ImageResponse)
def get_image(username: str, filename: str):
    # 1. Verify existence and get metadata (raises 404 if missing)
    metadata = s3_service.get_image_metadata(username, filename)

    # 2. Build pre-signed URL
    url = s3_service.generate_presigned_url(username, filename, expires_in=PRESIGN_TTL)

    # 3. Extract storage date
    stored_at = s3_service.get_stored_at(metadata)

    return ImageResponse(
        username=username,
        filename=filename,
        presigned_url=url,
        stored_at=stored_at,
        expires_in_seconds=PRESIGN_TTL,
    )


# ── global error handler ───────────────────────────────────────────────────────

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(error=exc.detail).model_dump(),
    )