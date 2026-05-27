"""Phase 0: Source input normalization → standard Markdown.

Supports three input modes:
  - text: Plain text prompt (passthrough)
  - url: Fetch web page, extract main content as Markdown (stub)
  - file: Parse PDF/DOCX into Markdown (stub)

All paths converge into a single normalized Markdown string consumed by Phase 1.
"""

from __future__ import annotations

import logging
from enum import Enum

logger = logging.getLogger("ppt-platform.document_parser")


class InputMode(str, Enum):
    text = "text"
    url = "url"
    file = "file"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def normalize_input(
    mode: InputMode,
    content: str,
    *,
    file_bytes: bytes | None = None,
    filename: str = "",
) -> str:
    """Normalize any supported input into a plain Markdown string.

    Args:
        mode: One of text, url, or file.
        content: The raw text prompt (for text mode) or URL (for url mode).
        file_bytes: Raw file content (required for file mode).
        filename: Original filename (used to detect type in file mode).

    Returns:
        A Markdown-formatted string ready for the Phase 1 strategist.
    """
    if mode == InputMode.text:
        return _normalize_text(content)

    if mode == InputMode.url:
        return await _normalize_url(content)

    if mode == InputMode.file:
        if file_bytes is None:
            raise ValueError("file_bytes is required for file mode")
        return await _normalize_file(file_bytes, filename)

    raise ValueError(f"Unknown input mode: {mode}")


# ---------------------------------------------------------------------------
# Mode-specific normalizers
# ---------------------------------------------------------------------------


def _normalize_text(prompt: str) -> str:
    """Plain text: return as-is, wrapped in a minimal Markdown structure."""
    return prompt.strip()


async def _normalize_url(url: str) -> str:
    """URL stub: fetch page and extract readable content.

    TODO: Integrate a proper readability extraction library (e.g. trafilatura,
    newspaper3k, or a headless browser fetch). For now returns a placeholder
    so the pipeline doesn't break on URL input.
    """
    logger.warning(f"URL parser stub called for: {url}")
    return (
        f"# Web Content from {url}\n\n"
        f"[URL extraction is not yet implemented. "
        f"The strategist will use the URL as context.]\n"
    )


async def _normalize_file(file_bytes: bytes, filename: str) -> str:
    """File stub: route PDF/DOCX/TXT to appropriate extractors.

    TODO:
      - PDF: PyPDF2 / pdfplumber → text → Markdown
      - DOCX: python-docx → paragraphs → Markdown
      - TXT: direct decode
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "pdf":
        return await _extract_pdf(file_bytes, filename)
    elif ext in ("docx", "doc"):
        return await _extract_docx(file_bytes, filename)
    elif ext in ("txt", "md", "markdown"):
        return _extract_text(file_bytes, filename)
    else:
        raise ValueError(f"Unsupported file type: .{ext}")


# ---------------------------------------------------------------------------
# File-type extractors (stubs)
# ---------------------------------------------------------------------------


async def _extract_pdf(file_bytes: bytes, filename: str) -> str:
    logger.warning(f"PDF parser stub called for: {filename} ({len(file_bytes)} bytes)")
    return (
        f"# PDF Content from {filename}\n\n"
        f"[PDF extraction is not yet implemented. "
        f"The strategist will use the filename as context.]\n"
    )


async def _extract_docx(file_bytes: bytes, filename: str) -> str:
    logger.warning(f"DOCX parser stub called for: {filename} ({len(file_bytes)} bytes)")
    return (
        f"# Document Content from {filename}\n\n"
        f"[DOCX extraction is not yet implemented. "
        f"The strategist will use the filename as context.]\n"
    )


def _extract_text(file_bytes: bytes, filename: str) -> str:
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1", errors="replace")
