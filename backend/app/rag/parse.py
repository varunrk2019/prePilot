from __future__ import annotations

import io

MAX_BYTES = 5 * 1024 * 1024
ALLOWED = {".txt", ".md", ".pdf", ".docx"}


class DocumentError(ValueError):
    pass


def parse_document(filename: str, data: bytes) -> str:
    """Extract plain text from a txt/md/pdf/docx upload. Raises DocumentError on bad input."""
    if len(data) > MAX_BYTES:
        raise DocumentError("file too large (max 5 MB)")
    name = filename.lower()
    ext = name[name.rfind("."):] if "." in name else ""
    if ext not in ALLOWED:
        raise DocumentError("unsupported file type; use txt, md, pdf or docx")
    try:
        if ext in (".txt", ".md"):
            text = data.decode("utf-8", errors="replace")
        elif ext == ".pdf":
            from pypdf import PdfReader

            text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
        else:
            from docx import Document

            text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    except Exception as exc:  # noqa: BLE001 - parsers raise many types
        raise DocumentError(f"could not read file ({type(exc).__name__})") from exc
    text = text.strip()
    if not text:
        raise DocumentError("no text found in file")
    return text
