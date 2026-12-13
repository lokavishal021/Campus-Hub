"""Safe PDF upload validation and local storage helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import BinaryIO
from uuid import uuid4

from app.core.config import settings

ALLOWED_PDF_CONTENT_TYPES = frozenset(
    {
        "",
        "application/pdf",
        "application/x-pdf",
        "application/octet-stream",
    }
)
PDF_MAGIC_HEADER = b"%PDF-"
DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MB

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_-]+")
_MULTI_UNDERSCORE_RE = re.compile(r"_+")


class FileValidationError(ValueError):
    """Raised when an uploaded file fails PDF or size validation."""


@dataclass(frozen=True)
class StoredFileResult:
    """Public metadata for a stored PDF upload without exposing local paths."""

    stored_filename: str
    original_filename: str
    file_type: str
    size_bytes: int
    file_size: str
    file_url: str


def sanitize_filename(filename: str) -> str:
    """Sanitize an uploaded filename to a safe ``<stem>.pdf`` name."""
    if not isinstance(filename, str) or not filename.strip():
        raise FileValidationError("Filename is required.")

    # Drop any directory components or null bytes before inspecting the name.
    cleaned = filename.replace("\x00", "").strip()
    leaf_name = Path(cleaned.replace("\\", "/")).name
    if not leaf_name or leaf_name in {".", ".."}:
        raise FileValidationError("Invalid filename.")

    suffix = Path(leaf_name).suffix.lower()
    if suffix != ".pdf":
        raise FileValidationError("Only PDF files (.pdf) are allowed.")

    raw_stem = Path(leaf_name).stem
    safe_stem = _SAFE_STEM_RE.sub("_", raw_stem)
    safe_stem = _MULTI_UNDERSCORE_RE.sub("_", safe_stem).strip("_-")
    if not safe_stem:
        safe_stem = "document"

    return f"{safe_stem[:80]}.pdf"


def generate_unique_filename(sanitized_filename: str) -> str:
    """Append a short random suffix so uploads never overwrite each other."""
    stem = Path(sanitized_filename).stem
    suffix = Path(sanitized_filename).suffix.lower() or ".pdf"
    return f"{stem}_{uuid4().hex[:10]}{suffix}"


def format_file_size(size_bytes: int) -> str:
    """Format a byte count as a human-readable string (B, KB, or MB)."""
    if isinstance(size_bytes, bool) or not isinstance(size_bytes, int) or size_bytes < 0:
        raise ValueError("File size must be a non-negative integer.")
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def build_file_url(stored_filename: str, *, base_url: str | None = None) -> str:
    """Build a frontend-compatible ``/uploads/<filename>`` URL."""
    effective_base = (settings.BASE_URL if base_url is None else base_url).rstrip("/")
    safe_name = Path(stored_filename).name
    return f"{effective_base}/uploads/{safe_name}"


def validate_pdf_upload(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> str:
    """Validate PDF filename, content type, size, and header magic bytes."""
    sanitized_name = sanitize_filename(filename)

    normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized_type not in ALLOWED_PDF_CONTENT_TYPES:
        raise FileValidationError(
            f"Unsupported content type {content_type!r}. Only PDF uploads are allowed."
        )

    if not isinstance(content, (bytes, bytearray)) or len(content) == 0:
        raise FileValidationError("Uploaded PDF file cannot be empty.")

    if len(content) > max_bytes:
        raise FileValidationError(
            f"Uploaded PDF exceeds the maximum allowed size of {format_file_size(max_bytes)}."
        )

    if not bytes(content).lstrip().startswith(PDF_MAGIC_HEADER):
        raise FileValidationError("Uploaded file content is not a valid PDF document.")

    return sanitized_name


def save_pdf_bytes(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> StoredFileResult:
    """Validate and store uploaded PDF bytes, returning public file metadata."""
    sanitized_name = validate_pdf_upload(
        filename=filename,
        content=content,
        content_type=content_type,
        max_bytes=max_bytes,
    )

    target_dir = (settings.upload_path if upload_dir is None else Path(upload_dir)).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)

    unique_name = generate_unique_filename(sanitized_name)
    destination = (target_dir / unique_name).resolve()
    if destination.parent != target_dir:
        raise FileValidationError("Invalid upload destination.")

    destination.write_bytes(bytes(content))
    size_bytes = len(content)

    return StoredFileResult(
        stored_filename=unique_name,
        original_filename=Path(filename.replace("\\", "/")).name,
        file_type="PDF",
        size_bytes=size_bytes,
        file_size=format_file_size(size_bytes),
        file_url=build_file_url(unique_name, base_url=base_url),
    )


def save_pdf_stream(
    *,
    filename: str,
    stream: BinaryIO,
    content_type: str | None = None,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> StoredFileResult:
    """Read a binary stream safely up to ``max_bytes + 1`` and store the PDF."""
    data = stream.read(max_bytes + 1)
    return save_pdf_bytes(
        filename=filename,
        content=data,
        content_type=content_type,
        upload_dir=upload_dir,
        base_url=base_url,
        max_bytes=max_bytes,
    )
