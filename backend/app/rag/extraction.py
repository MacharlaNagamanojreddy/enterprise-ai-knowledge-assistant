"""Text extraction for PDF, DOCX and TXT files.

PDF text is kept per page so later citations can point at a page number.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """The file could not be turned into text. The message is safe to show users."""


@dataclass(frozen=True)
class PageText:
    text: str
    page_number: int | None  # 1-based for PDFs; None for formats without pages


def _extract_pdf(path: Path) -> list[PageText]:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            try:
                reader.decrypt("")  # many "protected" PDFs only have an owner password
            except Exception as exc:
                raise ExtractionError("PDF is password-protected") from exc
        pages = []
        for i, page in enumerate(reader.pages, start=1):
            try:
                pages.append(PageText(page.extract_text() or "", i))
            except Exception:  # one broken page shouldn't sink the whole document
                logger.warning("Could not extract text from page %d of %s", i, path.name)
        return pages
    except ExtractionError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ExtractionError("PDF file is corrupted or unreadable") from exc


def _extract_docx(path: Path) -> list[PageText]:
    import zipfile

    from docx import Document as DocxDocument
    from docx.opc.exceptions import PackageNotFoundError

    try:
        doc = DocxDocument(str(path))
    except (PackageNotFoundError, zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
        raise ExtractionError("DOCX file is corrupted or unreadable") from exc

    blocks: list[str] = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            # Merged cells repeat the same text; keep each value once per row.
            unique = list(dict.fromkeys(c for c in cells if c))
            if unique:
                blocks.append(" | ".join(unique))
    return [PageText("\n\n".join(blocks), None)]


def _extract_txt(path: Path) -> list[PageText]:
    try:
        return [PageText(path.read_text(encoding="utf-8-sig"), None)]
    except UnicodeDecodeError as exc:
        raise ExtractionError("Text file is not valid UTF-8") from exc


_EXTRACTORS = {".pdf": _extract_pdf, ".docx": _extract_docx, ".txt": _extract_txt}


def extract_text(path: Path) -> list[PageText]:
    extractor = _EXTRACTORS.get(path.suffix.lower())
    if extractor is None:
        raise ExtractionError(f"Unsupported file type: {path.suffix}")
    if not path.exists():
        raise ExtractionError("Stored file is missing")
    return extractor(path)
