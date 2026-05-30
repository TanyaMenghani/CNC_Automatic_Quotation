import shutil
import uuid
from pathlib import Path
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import UnsupportedFileTypeError, FileTooLargeError

ALLOWED_STEP_EXTENSIONS = {".step", ".stp"}
ALLOWED_DRAWING_EXTENSIONS = {".pdf"}


class FileManager:
    """
    Handles saving uploaded files to disk.
    In production, swap the local save logic for S3/GCS.
    """

    def __init__(self):
        # Make sure the upload directories exist
        settings.step_upload_dir.mkdir(parents=True, exist_ok=True)
        settings.drawing_upload_dir.mkdir(parents=True, exist_ok=True)

    def _validate_step_file(self, file: UploadFile) -> None:
        ext = Path(file.filename).suffix.lower()
        if ext not in ALLOWED_STEP_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"STEP files must have extension .step or .stp, got '{ext}'"
            )

    def _validate_drawing_file(self, file: UploadFile) -> None:
        ext = Path(file.filename).suffix.lower()
        if ext not in ALLOWED_DRAWING_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"Drawing files must be PDF, got '{ext}'"
            )

    async def save_step_file(self, file: UploadFile, rfq_id: str) -> str:
        """Save a STEP file and return its path."""
        self._validate_step_file(file)
        ext = Path(file.filename).suffix.lower()
        filename = f"{rfq_id}{ext}"
        dest = settings.step_upload_dir / filename

        with open(dest, "wb") as f:
            content = await file.read()
            if len(content) > settings.max_file_size_bytes:
                raise FileTooLargeError(
                    f"File size {len(content) / 1024 / 1024:.1f}MB exceeds limit of {settings.max_file_size_mb}MB"
                )
            f.write(content)

        return str(dest)

    async def save_drawing_file(self, file: UploadFile, rfq_id: str) -> str:
        """Save a PDF drawing and return its path."""
        self._validate_drawing_file(file)
        filename = f"{rfq_id}.pdf"
        dest = settings.drawing_upload_dir / filename

        with open(dest, "wb") as f:
            content = await file.read()
            if len(content) > settings.max_file_size_bytes:
                raise FileTooLargeError(
                    f"File size {len(content) / 1024 / 1024:.1f}MB exceeds limit of {settings.max_file_size_mb}MB"
                )
            f.write(content)

        return str(dest)
