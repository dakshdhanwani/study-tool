"""Lightweight checks for uploads that may need OCR."""
from __future__ import annotations

PDF_OCR_TEXT_MINIMUM = 20


def pdf_needs_ocr(data: bytes) -> bool:
    """Check for pages that the PDF parser would send for OCR."""
    try:
        import fitz
    except ImportError:
        return False

    try:
        with fitz.open(stream=data, filetype="pdf") as document:
            return any(len(page.get_text("text").strip()) < PDF_OCR_TEXT_MINIMUM for page in document)
    except (RuntimeError, ValueError):
        # Let the ingestion pipeline handle unreadable files.
        return False
