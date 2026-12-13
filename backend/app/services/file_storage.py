"""Safe multi-format academic file validation and local storage helpers."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from typing import BinaryIO
from urllib.parse import urlparse
from uuid import uuid4
import zipfile

from app.core.config import settings

DEFAULT_MAX_FILE_BYTES = 25 * 1024 * 1024  # 25 MB

PDF_MAGIC_HEADER = b"%PDF-"
OLE2_MAGIC_HEADER = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"
RTF_MAGIC_HEADER = b"{\\rtf"
ZIP_MAGIC_HEADERS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
JPEG_MAGIC_HEADER = b"\xFF\xD8\xFF"
PNG_MAGIC_HEADER = b"\x89PNG\r\n\x1a\n"

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_-]+")
_MULTI_UNDERSCORE_RE = re.compile(r"_+")


@dataclass(frozen=True)
class FileFormatSpec:
    """Validation and metadata rules for an allowed academic file extension."""

    extension: str
    file_type: str
    canonical_mime: str
    allowed_mimes: frozenset[str]
    signature_kind: str
    ooxml_prefix: str = ""


ALLOWED_FILE_SPECS: dict[str, FileFormatSpec] = {
    ".pdf": FileFormatSpec(
        extension=".pdf",
        file_type="PDF",
        canonical_mime="application/pdf",
        allowed_mimes=frozenset(
            {"", "application/pdf", "application/x-pdf", "application/octet-stream"}
        ),
        signature_kind="pdf",
    ),
    ".doc": FileFormatSpec(
        extension=".doc",
        file_type="DOC",
        canonical_mime="application/msword",
        allowed_mimes=frozenset(
            {"", "application/msword", "application/octet-stream"}
        ),
        signature_kind="ole2_or_rtf",
    ),
    ".docx": FileFormatSpec(
        extension=".docx",
        file_type="DOCX",
        canonical_mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        allowed_mimes=frozenset(
            {
                "",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "application/zip",
                "application/octet-stream",
            }
        ),
        signature_kind="ooxml",
        ooxml_prefix="word/",
    ),
    ".ppt": FileFormatSpec(
        extension=".ppt",
        file_type="PPT",
        canonical_mime="application/vnd.ms-powerpoint",
        allowed_mimes=frozenset(
            {"", "application/vnd.ms-powerpoint", "application/octet-stream"}
        ),
        signature_kind="ole2",
    ),
    ".pptx": FileFormatSpec(
        extension=".pptx",
        file_type="PPTX",
        canonical_mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        allowed_mimes=frozenset(
            {
                "",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "application/zip",
                "application/octet-stream",
            }
        ),
        signature_kind="ooxml",
        ooxml_prefix="ppt/",
    ),
    ".xls": FileFormatSpec(
        extension=".xls",
        file_type="XLS",
        canonical_mime="application/vnd.ms-excel",
        allowed_mimes=frozenset(
            {"", "application/vnd.ms-excel", "application/octet-stream"}
        ),
        signature_kind="ole2",
    ),
    ".xlsx": FileFormatSpec(
        extension=".xlsx",
        file_type="XLSX",
        canonical_mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        allowed_mimes=frozenset(
            {
                "",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "application/zip",
                "application/octet-stream",
            }
        ),
        signature_kind="ooxml",
        ooxml_prefix="xl/",
    ),
    ".jpg": FileFormatSpec(
        extension=".jpg",
        file_type="JPG",
        canonical_mime="image/jpeg",
        allowed_mimes=frozenset(
            {"", "image/jpeg", "image/jpg", "image/pjpeg", "application/octet-stream"}
        ),
        signature_kind="jpeg",
    ),
    ".jpeg": FileFormatSpec(
        extension=".jpeg",
        file_type="JPEG",
        canonical_mime="image/jpeg",
        allowed_mimes=frozenset(
            {"", "image/jpeg", "image/jpg", "image/pjpeg", "application/octet-stream"}
        ),
        signature_kind="jpeg",
    ),
    ".png": FileFormatSpec(
        extension=".png",
        file_type="PNG",
        canonical_mime="image/png",
        allowed_mimes=frozenset(
            {"", "image/png", "application/octet-stream"}
        ),
        signature_kind="png",
    ),
    ".webp": FileFormatSpec(
        extension=".webp",
        file_type="WEBP",
        canonical_mime="image/webp",
        allowed_mimes=frozenset(
            {"", "image/webp", "application/octet-stream"}
        ),
        signature_kind="webp",
    ),
    ".txt": FileFormatSpec(
        extension=".txt",
        file_type="TXT",
        canonical_mime="text/plain",
        allowed_mimes=frozenset(
            {"", "text/plain", "application/octet-stream"}
        ),
        signature_kind="text",
    ),
    ".csv": FileFormatSpec(
        extension=".csv",
        file_type="CSV",
        canonical_mime="text/csv",
        allowed_mimes=frozenset(
            {
                "",
                "text/csv",
                "application/csv",
                "application/vnd.ms-excel",
                "text/plain",
                "application/octet-stream",
            }
        ),
        signature_kind="text",
    ),
}

ALLOWED_EXTENSIONS = frozenset(ALLOWED_FILE_SPECS.keys())
ALLOWED_PDF_CONTENT_TYPES = ALLOWED_FILE_SPECS[".pdf"].allowed_mimes


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, MIME, signature, or size validation."""


@dataclass(frozen=True)
class StoredFileResult:
    """Public metadata for a stored academic upload without exposing local paths."""

    stored_filename: str
    original_filename: str
    file_type: str
    file_extension: str
    mime_type: str
    size_bytes: int
    file_size: str
    file_url: str


def sanitize_filename(filename: str) -> str:
    """Sanitize an uploaded filename to a safe ``<stem><ext>`` name."""
    if not isinstance(filename, str) or not filename.strip():
        raise FileValidationError("Filename is required.")

    # Drop any directory components or null bytes before inspecting the name.
    cleaned = filename.replace("\x00", "").strip()
    leaf_name = Path(cleaned.replace("\\", "/")).name
    if not leaf_name or leaf_name in {".", ".."}:
        raise FileValidationError("Invalid filename.")

    suffix = Path(leaf_name).suffix.lower()
    if suffix not in ALLOWED_FILE_SPECS:
        allowed_list = ", ".join(sorted(ALLOWED_FILE_SPECS))
        raise FileValidationError(
            f"Unsupported file extension {suffix or '<none>'!r}. Allowed: {allowed_list}."
        )

    raw_stem = Path(leaf_name).stem
    safe_stem = _SAFE_STEM_RE.sub("_", raw_stem)
    safe_stem = _MULTI_UNDERSCORE_RE.sub("_", safe_stem).strip("_-")
    if not safe_stem:
        safe_stem = "document"

    return f"{safe_stem[:80]}{suffix}"


def generate_unique_filename(sanitized_filename: str) -> str:
    """Append a short random suffix so uploads never overwrite each other."""
    stem = Path(sanitized_filename).stem
    suffix = Path(sanitized_filename).suffix.lower()
    if suffix not in ALLOWED_FILE_SPECS:
        suffix = ".pdf"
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


def resolve_uploaded_file_path(
    file_url: str | None,
    *,
    upload_dir: Path | None = None,
) -> Path | None:
    """Return the safe local upload path for a ``/uploads/<file>`` URL, or ``None``.

    Rejects empty URLs, external/non-upload paths, path traversal segments,
    symlinks escaping ``upload_dir``, and unsupported/system filenames.
    """
    if not isinstance(file_url, str) or not file_url.strip():
        return None

    parsed = urlparse(file_url.strip())
    url_path = parsed.path or ""
    if not url_path.startswith("/uploads/"):
        return None

    relative_name = url_path[len("/uploads/"):]
    if (
        not relative_name
        or "/" in relative_name
        or "\\" in relative_name
        or "\x00" in relative_name
        or relative_name in {".", "..", ".gitkeep"}
        or Path(relative_name).suffix.lower() not in ALLOWED_FILE_SPECS
    ):
        return None

    target_dir = (settings.upload_path if upload_dir is None else Path(upload_dir)).resolve()
    candidate = (target_dir / relative_name).resolve()
    if candidate.parent != target_dir:
        return None
    return candidate


def resolve_uploaded_pdf_path(
    file_url: str | None,
    *,
    upload_dir: Path | None = None,
) -> Path | None:
    """Backward-compatible alias resolving any supported uploaded file path."""
    return resolve_uploaded_file_path(file_url, upload_dir=upload_dir)


def delete_uploaded_file(
    file_url: str | None,
    *,
    upload_dir: Path | None = None,
) -> bool:
    """Safely delete an uploaded file inside ``upload_dir`` if present."""
    candidate = resolve_uploaded_file_path(file_url, upload_dir=upload_dir)
    if candidate is None or not candidate.is_file():
        return False
    candidate.unlink()
    return True


def delete_uploaded_pdf(
    file_url: str | None,
    *,
    upload_dir: Path | None = None,
) -> bool:
    """Backward-compatible alias deleting an uploaded file inside ``upload_dir``."""
    return delete_uploaded_file(file_url, upload_dir=upload_dir)


def _validate_file_signature(spec: FileFormatSpec, raw_bytes: bytes) -> None:
    """Verify magic bytes / structural signature matches the declared extension."""
    kind = spec.signature_kind

    if kind == "pdf":
        if not raw_bytes.lstrip().startswith(PDF_MAGIC_HEADER):
            raise FileValidationError("Uploaded file content is not a valid PDF document.")
        return

    if kind == "ole2":
        if not raw_bytes.startswith(OLE2_MAGIC_HEADER):
            raise FileValidationError(
                f"Uploaded file content does not match {spec.file_type} binary signature."
            )
        return

    if kind == "ole2_or_rtf":
        if not (
            raw_bytes.startswith(OLE2_MAGIC_HEADER)
            or raw_bytes.lstrip().startswith(RTF_MAGIC_HEADER)
        ):
            raise FileValidationError(
                "Uploaded file content does not match DOC document signature."
            )
        return

    if kind == "ooxml":
        if not raw_bytes.startswith(ZIP_MAGIC_HEADERS):
            raise FileValidationError(
                f"Uploaded file content is not a valid {spec.file_type} archive."
            )
        try:
            with zipfile.ZipFile(BytesIO(raw_bytes)) as archive:
                names = set(archive.namelist())
        except zipfile.BadZipFile as exc:
            raise FileValidationError(
                f"Uploaded {spec.file_type} archive is corrupted or invalid."
            ) from exc

        has_content_types = "[Content_Types].xml" in names
        has_format_folder = any(name.startswith(spec.ooxml_prefix) for name in names)
        if not (has_content_types and has_format_folder):
            raise FileValidationError(
                f"Uploaded archive does not match {spec.file_type} structure."
            )
        return

    if kind == "jpeg":
        if not raw_bytes.startswith(JPEG_MAGIC_HEADER):
            raise FileValidationError("Uploaded file content is not a valid JPEG image.")
        return

    if kind == "png":
        if not raw_bytes.startswith(PNG_MAGIC_HEADER):
            raise FileValidationError("Uploaded file content is not a valid PNG image.")
        return

    if kind == "webp":
        if len(raw_bytes) < 12 or raw_bytes[:4] != b"RIFF" or raw_bytes[8:12] != b"WEBP":
            raise FileValidationError("Uploaded file content is not a valid WEBP image.")
        return

    if kind == "text":
        if b"\x00" in raw_bytes:
            raise FileValidationError(
                f"Uploaded {spec.file_type} file contains binary null bytes."
            )
        try:
            raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FileValidationError(
                f"Uploaded {spec.file_type} file must be valid UTF-8 text."
            ) from exc
        return


def validate_uploaded_file(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> tuple[str, FileFormatSpec, str]:
    """Validate filename extension, MIME type, size, and file signature."""
    sanitized_name = sanitize_filename(filename)
    ext = Path(sanitized_name).suffix.lower()
    spec = ALLOWED_FILE_SPECS[ext]

    normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
    if normalized_type not in spec.allowed_mimes:
        raise FileValidationError(
            f"Unsupported content type {content_type!r} for {spec.file_type} file ({ext})."
        )

    if not isinstance(content, (bytes, bytearray)) or len(content) == 0:
        raise FileValidationError("Uploaded file cannot be empty.")

    raw_bytes = bytes(content)
    if len(raw_bytes) > max_bytes:
        raise FileValidationError(
            f"Uploaded file exceeds the maximum allowed size of {format_file_size(max_bytes)}."
        )

    _validate_file_signature(spec, raw_bytes)

    resolved_mime = (
        normalized_type
        if normalized_type and normalized_type != "application/octet-stream"
        else spec.canonical_mime
    )
    return sanitized_name, spec, resolved_mime


def validate_pdf_upload(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> str:
    """Validate an uploaded PDF and return its sanitized filename."""
    sanitized_name, spec, _ = validate_uploaded_file(
        filename=filename,
        content=content,
        content_type=content_type,
        max_bytes=max_bytes,
    )
    if spec.extension != ".pdf":
        raise FileValidationError("Only PDF files (.pdf) are allowed.")
    return sanitized_name


def save_uploaded_bytes(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> StoredFileResult:
    """Validate and store uploaded file bytes, returning public file metadata."""
    sanitized_name, spec, resolved_mime = validate_uploaded_file(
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

    raw_bytes = bytes(content)
    destination.write_bytes(raw_bytes)
    size_bytes = len(raw_bytes)

    return StoredFileResult(
        stored_filename=unique_name,
        original_filename=Path(filename.replace("\\", "/")).name,
        file_type=spec.file_type,
        file_extension=spec.extension,
        mime_type=resolved_mime,
        size_bytes=size_bytes,
        file_size=format_file_size(size_bytes),
        file_url=build_file_url(unique_name, base_url=base_url),
    )


def save_uploaded_stream(
    *,
    filename: str,
    stream: BinaryIO,
    content_type: str | None = None,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> StoredFileResult:
    """Read a binary stream safely up to ``max_bytes + 1`` and store the file."""
    data = stream.read(max_bytes + 1)
    return save_uploaded_bytes(
        filename=filename,
        content=data,
        content_type=content_type,
        upload_dir=upload_dir,
        base_url=base_url,
        max_bytes=max_bytes,
    )


def save_pdf_bytes(
    *,
    filename: str,
    content: bytes,
    content_type: str | None = None,
    upload_dir: Path | None = None,
    base_url: str | None = None,
    max_bytes: int = DEFAULT_MAX_FILE_BYTES,
) -> StoredFileResult:
    """Validate and store uploaded PDF bytes (backward-compatible helper)."""
    validate_pdf_upload(
        filename=filename,
        content=content,
        content_type=content_type,
        max_bytes=max_bytes,
    )
    return save_uploaded_bytes(
        filename=filename,
        content=content,
        content_type=content_type,
        upload_dir=upload_dir,
        base_url=base_url,
        max_bytes=max_bytes,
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
