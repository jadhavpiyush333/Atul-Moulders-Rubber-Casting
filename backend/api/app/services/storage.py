import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException, status

from app.core.config import get_settings

ALLOWED_IMAGE_SIGNATURES: dict[bytes, str] = {
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"RIFF": "image/webp",
}


def detect_allowed_image_mime(data: bytes) -> str:
    for sig, mime in ALLOWED_IMAGE_SIGNATURES.items():
        if data.startswith(sig):
            if sig == b"RIFF" and data[8:12] != b"WEBP":
                continue
            return mime
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Only PNG, JPEG, or WebP images are permitted.",
    )


def save_private_customer_file(customer_id: str, data: bytes) -> tuple[str, str, int, str]:
    settings = get_settings()
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file upload is not allowed.")
    if len(data) > settings.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File exceeds maximum upload limit.")

    mime_type = detect_allowed_image_mime(data)
    ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[mime_type]
    sha256_hex = hashlib.sha256(data).hexdigest()

    safe_rel_path = f"customers/{customer_id}/{uuid.uuid4()}.{ext}"
    if settings.STORAGE_BACKEND == "local_private":
        root = Path(settings.LOCAL_STORAGE_ROOT).resolve()
        target = (root / "customer-references" / safe_rel_path).resolve()
        if not str(target).startswith(str(root)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Storage is selected but has not been implemented.",
        )

    return safe_rel_path, mime_type, len(data), sha256_hex
