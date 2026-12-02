from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_auth
from app.db.models import Document, SessionRow
from app.rag.parse import MAX_BYTES, DocumentError
from app.rag.service import delete_document, store_document

router = APIRouter(dependencies=[Depends(require_auth)])


def _brief(d: Document) -> dict:
    return {"id": d.id, "session_id": d.session_id, "kind": d.kind, "filename": d.filename,
            "chars": len(d.text)}


async def _upload(db: Session, session_id: int | None, kind: str, file: UploadFile) -> dict:
    data = await file.read(MAX_BYTES + 1)
    try:
        doc = store_document(db, session_id=session_id, kind=kind, filename=file.filename or "",
                             data=data)
    except DocumentError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _brief(doc)


@router.post("/documents", status_code=201)
async def upload_profile_document(
    file: UploadFile = File(...), kind: Literal["resume", "jd", "other"] = Form("resume"),
    db: Session = Depends(get_db),
) -> dict:
    return await _upload(db, None, kind, file)


@router.post("/sessions/{session_id}/documents", status_code=201)
async def upload_session_document(
    session_id: int, file: UploadFile = File(...),
    kind: Literal["resume", "jd", "other"] = Form("other"), db: Session = Depends(get_db),
) -> dict:
    if db.get(SessionRow, session_id) is None:
        raise HTTPException(404, "session not found")
    return await _upload(db, session_id, kind, file)


@router.get("/documents")
def list_documents(db: Session = Depends(get_db)) -> list[dict]:
    return [_brief(d) for d in db.scalars(select(Document).order_by(Document.id.desc()))]


@router.delete("/documents/{doc_id}", status_code=204)
def remove_document(doc_id: int, db: Session = Depends(get_db)) -> None:
    if not delete_document(db, doc_id):
        raise HTTPException(404, "document not found")
