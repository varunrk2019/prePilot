from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_cfg, get_db, require_auth
from app.config import Settings
from app.db.models import AnswerRow, Chunk, Document, SessionRow, TranscriptTurn
from app.llm.prompts import SUMMARY_SYSTEM, fence
from app.llm.util import complete, failure_text

router = APIRouter(dependencies=[Depends(require_auth)])


class SessionIn(BaseModel):
    company: str = Field("", max_length=200)
    role: str = Field("", max_length=200)
    kind: Literal["interview", "sales_call", "meeting"] = "interview"
    job_description: str = Field("", max_length=20000)


def _brief(r: SessionRow) -> dict:
    return {
        "id": r.id, "created_at": r.created_at.isoformat(), "company": r.company, "role": r.role,
        "kind": r.kind, "seconds_used": r.seconds_used, "has_summary": bool(r.summary),
    }


def _get(db: Session, session_id: int) -> SessionRow:
    row = db.get(SessionRow, session_id)
    if row is None:
        raise HTTPException(404, "session not found")
    return row


@router.post("/sessions", status_code=201)
def create_session(body: SessionIn, db: Session = Depends(get_db)) -> dict:
    row = SessionRow(**body.model_dump())
    db.add(row)
    db.flush()
    return _brief(row)


@router.get("/sessions")
def list_sessions(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(SessionRow).order_by(SessionRow.id.desc()).limit(100))
    return [_brief(r) for r in rows]


@router.get("/sessions/{session_id}")
def get_session(session_id: int, db: Session = Depends(get_db)) -> dict:
    row = _get(db, session_id)
    turns = db.scalars(select(TranscriptTurn).where(TranscriptTurn.session_id == session_id)
                       .order_by(TranscriptTurn.id))
    answers = db.scalars(select(AnswerRow).where(AnswerRow.session_id == session_id)
                         .order_by(AnswerRow.id))
    return {
        **_brief(row), "job_description": row.job_description, "summary": row.summary,
        "turns": [{"speaker": t.speaker, "text": t.text} for t in turns],
        "answers": [{"question": a.question, "type": a.qtype, "text": a.text} for a in answers],
    }


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db)) -> None:
    _get(db, session_id)
    doc_ids = list(db.scalars(select(Document.id).where(Document.session_id == session_id)))
    if doc_ids:
        db.execute(delete(Chunk).where(Chunk.document_id.in_(doc_ids)))
    db.execute(delete(Document).where(Document.session_id == session_id))
    db.execute(delete(TranscriptTurn).where(TranscriptTurn.session_id == session_id))
    db.execute(delete(AnswerRow).where(AnswerRow.session_id == session_id))
    db.execute(delete(SessionRow).where(SessionRow.id == session_id))


@router.delete("/sessions/{session_id}/transcript", status_code=204)
def delete_transcript(session_id: int, db: Session = Depends(get_db)) -> None:
    _get(db, session_id)
    db.execute(delete(TranscriptTurn).where(TranscriptTurn.session_id == session_id))
    db.execute(delete(AnswerRow).where(AnswerRow.session_id == session_id))


@router.post("/sessions/{session_id}/summary")
async def summarise(
    session_id: int, request: Request, db: Session = Depends(get_db),
    cfg: Settings = Depends(get_cfg),
) -> dict:
    row = _get(db, session_id)
    turns = list(db.scalars(select(TranscriptTurn).where(TranscriptTurn.session_id == session_id)
                            .order_by(TranscriptTurn.id)))
    if not turns:
        raise HTTPException(400, "no transcript to summarise")
    convo = "\n".join(f"{t.speaker}: {t.text}" for t in turns)[-30000:]
    text = await complete(
        request.app.state.llm_getter(), system=SUMMARY_SYSTEM,
        user=f"<transcript>\n{fence(convo)}\n</transcript>", model=cfg.fast_model, max_tokens=600,
    )
    if not text:
        raise HTTPException(502, failure_text(request.app.state.llm_getter()))
    row.summary = text
    return {"summary": text}
