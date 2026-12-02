from __future__ import annotations

from sqlalchemy import ColumnElement, delete, or_, select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Document
from app.rag.chunk import chunk_text
from app.rag.parse import parse_document
from app.rag.retrieve import bm25_rank


def store_document(
    db: Session, *, session_id: int | None, kind: str, filename: str, data: bytes
) -> Document:
    text = parse_document(filename, data)
    doc = Document(session_id=session_id, kind=kind, filename=filename[:255], text=text)
    db.add(doc)
    db.flush()
    for pos, piece in enumerate(chunk_text(text)):
        db.add(Chunk(document_id=doc.id, session_id=session_id, position=pos, text=piece))
    db.flush()
    return doc


def delete_document(db: Session, doc_id: int) -> bool:
    doc = db.get(Document, doc_id)
    if doc is None:
        return False
    db.execute(delete(Chunk).where(Chunk.document_id == doc_id))
    db.delete(doc)
    return True


def retrieve_context(db: Session, session_id: int | None, query: str, k: int = 4) -> list[str]:
    """Top-k chunks from profile-level docs plus this session's docs.

    Falls back to the first chunks (the top of a resume) when nothing matches the query.
    """
    cond: ColumnElement[bool] = Chunk.session_id.is_(None)
    if session_id is not None:
        cond = or_(Chunk.session_id.is_(None), Chunk.session_id == session_id)
    chunks = list(db.scalars(select(Chunk).where(cond).order_by(Chunk.document_id, Chunk.position)))
    if not chunks:
        return []
    texts = [c.text for c in chunks]
    idx = bm25_rank(query, texts, k=k)
    if not idx:
        idx = list(range(min(k, len(texts))))
    return [texts[i] for i in idx]
