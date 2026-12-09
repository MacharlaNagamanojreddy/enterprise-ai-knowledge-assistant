"""Validation for uploaded files: extension, size and content signature.

The client's Content-Type header is ignored; the type is decided by the extension and
then confirmed against the file's leading bytes, so a renamed binary is rejected.
"""

import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath, PureWindowsPath
from typing import BinaryIO

from app.core.exceptions import AppError

READ_CHUNK = 1024 * 1024
SNIFF_BYTES = 8192

ALLOWED_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


class InvalidUploadError(AppError):
    status_code = 422
    detail = "Invalid file"


class FileTooLargeError(AppError):
    status_code = 413
    detail = "File is too large"


@dataclass
class ValidatedUpload:
    filename: str
    extension: str
    content_type: str
    size_bytes: int
    file: BinaryIO  # spooled copy positioned at 0; caller closes it


def sanitize_filename(raw: str | None) -> str:
    """Keep only the final path component, drop control characters, cap the length."""
    name = PureWindowsPath(PurePosixPath(raw or "").name).name
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C").strip(" .")
    if not name:
        raise InvalidUploadError("File name is missing")
    if len(name) > 255:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: 255 - len(ext) - 1] + "." + ext) if dot else name[:255]
    return name


def _check_signature(extension: str, head: bytes) -> None:
    if extension == ".pdf" and not head.startswith(b"%PDF-"):
        raise InvalidUploadError("File content is not a valid PDF")
    if extension == ".docx" and not head.startswith(b"PK\x03\x04"):
        raise InvalidUploadError("File content is not a valid DOCX document")
    if extension == ".txt":
        if b"\x00" in head:
            raise InvalidUploadError("Text file appears to be binary")
        try:
            # Allow a multi-byte character cut off at the sniff boundary.
            head.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start < len(head) - 3:
                raise InvalidUploadError("Text files must be UTF-8 encoded") from exc


def validate_upload(filename: str | None, source: BinaryIO, max_bytes: int) -> ValidatedUpload:
    name = sanitize_filename(filename)
    extension = PurePosixPath(name).suffix.lower()
    if extension not in ALLOWED_TYPES:
        allowed = ", ".join(e.lstrip(".").upper() for e in ALLOWED_TYPES)
        raise InvalidUploadError(f"Unsupported file type. Allowed: {allowed}")

    # Stream into a spooled temp file so the size limit is enforced without trusting headers.
    spool = tempfile.SpooledTemporaryFile(max_size=READ_CHUNK * 4)
    size = 0
    try:
        while chunk := source.read(READ_CHUNK):
            size += len(chunk)
            if size > max_bytes:
                raise FileTooLargeError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
            spool.write(chunk)
        if size == 0:
            raise InvalidUploadError("File is empty")
        spool.seek(0)
        _check_signature(extension, spool.read(SNIFF_BYTES))
        spool.seek(0)
    except BaseException:
        spool.close()
        raise

    return ValidatedUpload(name, extension, ALLOWED_TYPES[extension], size, spool)
