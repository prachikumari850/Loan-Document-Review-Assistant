import hashlib
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile, status


# Project root: loan-document-review-assistant/
PROJECT_ROOT = Path(__file__).resolve().parents[4]

UPLOAD_DIR = PROJECT_ROOT / "storage" / "uploads"

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
CHUNK_SIZE = 1024 * 1024  # 1 MB

ALLOWED_TYPES = {
    ".pdf": {
        "content_type": "application/pdf",
        "signature": b"%PDF-",
    },
    ".jpg": {
        "content_type": "image/jpeg",
        "signature": b"\xff\xd8\xff",
    },
    ".jpeg": {
        "content_type": "image/jpeg",
        "signature": b"\xff\xd8\xff",
    },
    ".png": {
        "content_type": "image/png",
        "signature": b"\x89PNG\r\n\x1a\n",
    },
}


async def save_uploaded_file(upload_file: UploadFile) -> dict:
    """
    Validate and save an uploaded file.

    Returns the generated filename, storage path,
    file size, and SHA-256 hash.
    """

    original_filename = Path(upload_file.filename or "").name
    extension = Path(original_filename).suffix.lower()

    file_type = ALLOWED_TYPES.get(extension)

    if not file_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF, JPG, JPEG, and PNG files are allowed.",
        )

    if upload_file.content_type != file_type["content_type"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File extension and content type do not match.",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}{extension}"
    final_path = UPLOAD_DIR / stored_filename
    temporary_path = UPLOAD_DIR / f"{stored_filename}.part"

    file_size = 0
    sha256_hash = hashlib.sha256()
    signature_checked = False

    try:
        with temporary_path.open("wb") as destination:

            while True:
                chunk = await upload_file.read(CHUNK_SIZE)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File size cannot exceed 10 MB.",
                    )

                # Validate the actual file signature.
                if not signature_checked:
                    expected_signature = file_type["signature"]

                    if not chunk.startswith(expected_signature):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The uploaded file content is invalid.",
                        )

                    signature_checked = True

                destination.write(chunk)
                sha256_hash.update(chunk)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is empty.",
            )

        if not signature_checked:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is invalid.",
            )

        temporary_path.replace(final_path)

        return {
            "original_filename": original_filename,
            "stored_filename": stored_filename,
            "storage_path": str(final_path),
            "content_type": file_type["content_type"],
            "file_size_bytes": file_size,
            "sha256": sha256_hash.hexdigest(),
        }

    except Exception:
        temporary_path.unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise

    finally:
        await upload_file.close()