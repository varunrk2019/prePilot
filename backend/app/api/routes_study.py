from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.answering import answer_question
from app.api.deps import get_cfg, require_auth
from app.config import Settings
from app.study.bank import BY_ID, TOPICS

router = APIRouter(prefix="/study", dependencies=[Depends(require_auth)])


class AnswerIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    qtype: Literal["behavioral", "technical", "coding", "system_design", "ai", "java", "database", "lld"] | None = None
    style: Literal["spoken", "concise", "star", "natural", "detailed"] = "spoken"
    role: str = Field("", max_length=200)
    company: str = Field("", max_length=200)
    job_description: str = Field("", max_length=20000)


@router.get("/topics")
def topics() -> list[dict]:
    return [{"id": t.id, "title": t.title, "count": len(t.questions)} for t in TOPICS]


@router.get("/questions")
def questions(topic: str = Query(max_length=40)) -> dict:
    t = BY_ID.get(topic)
    if t is None:
        raise HTTPException(404, "unknown topic")
    return {"topic": t.id, "title": t.title,
            "questions": [{"question": q, "qtype": t.qtype} for q in t.questions]}


@router.post("/answer")
async def answer(body: AnswerIn, request: Request, cfg: Settings = Depends(get_cfg)) -> dict:
    """A model answer in the interview voice, built from your résumé and reference notes."""
    r = await answer_question(
        request.app.state.llm_getter(), cfg, request.app.state.db, question=body.question,
        qtype=body.qtype, style=body.style, role=body.role, company=body.company,
        job_description=body.job_description,
    )
    if r.error:
        raise HTTPException(502, r.error)
    return {"answer": r.text, "qtype": r.qtype, "model": r.model, "warning": r.warning}
