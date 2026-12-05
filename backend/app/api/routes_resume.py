from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_cfg, get_db, require_auth
from app.config import Settings
from app.db.models import Document, SessionRow
from app.llm.prompts import RESUME_DIVE_SYSTEM, fence
from app.llm.util import complete, extract_json, failure_text
from app.rag.service import store_document

router = APIRouter(dependencies=[Depends(require_auth)])
MAX_RESUME_CHARS = 12000


class DeepDiveIn(BaseModel):
    max_points: int = Field(10, ge=1, le=20)


class TextDocIn(BaseModel):
    title: str = Field(max_length=200)
    kind: Literal["resume", "jd", "other", "facts"] = "facts"
    text: str = Field(min_length=1, max_length=50000)
    session_id: int | None = None


def _strs(v: object, limit: int, maxlen: int = 300) -> list[str]:
    return [str(x).strip()[:maxlen] for x in v if str(x).strip()][:limit] if isinstance(v, list) else []


@router.post("/resume/deep-dive")
async def deep_dive(
    body: DeepDiveIn, request: Request, db: Session = Depends(get_db), cfg: Settings = Depends(get_cfg),
) -> dict:
    """Interview prep for the résumé: likely follow-ups per point, and the details still missing."""
    docs = list(db.scalars(select(Document).where(Document.session_id.is_(None), Document.kind == "resume")
                           .order_by(Document.id)))
    if not docs:
        raise HTTPException(400, "upload your résumé first")
    resume = "\n\n".join(d.text for d in docs)[:MAX_RESUME_CHARS]
    text = await complete(
        request.app.state.llm_getter(), system=RESUME_DIVE_SYSTEM,
        user=f"Return at most {body.max_points} points.\n<resume>\n{fence(resume)}\n</resume>",
        model=cfg.strong_model, max_tokens=2500,
    )
    obj = extract_json(text)
    raw = obj.get("points") if obj else None
    if not isinstance(raw, list) or not raw:
        raise HTTPException(502, "résumé analysis unavailable" if text else failure_text(request.app.state.llm_getter()))
    points = []
    for p in raw[: body.max_points]:
        if not isinstance(p, dict) or not str(p.get("point", "")).strip():
            continue
        points.append({
            "point": str(p["point"]).strip()[:400],
            "why_asked": str(p.get("why_asked", "")).strip()[:300],
            "followups": _strs(p.get("followups"), 6),
            "concepts": _strs(p.get("concepts"), 8, 80),
            "missing": _strs(p.get("missing"), 5),
        })
    if not points:
        raise HTTPException(502, "résumé analysis unavailable")
    return {"points": points}


@router.post("/documents/text", status_code=201)
def save_text_document(body: TextDocIn, db: Session = Depends(get_db)) -> dict:
    """Save typed notes (for example your answers to the deep-dive questions) as searchable context."""
    if body.session_id is not None and db.get(SessionRow, body.session_id) is None:
        raise HTTPException(404, "session not found")
    name = (body.title.strip() or "notes")[:120] + ".txt"
    doc = store_document(db, session_id=body.session_id, kind=body.kind, filename=name,
                         data=body.text.encode("utf-8"))
    return {"id": doc.id, "kind": doc.kind, "filename": doc.filename, "chars": len(doc.text)}
