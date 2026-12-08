from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import get_cfg, require_auth
from app.config import Settings
from app.llm.prompts import MOCK_FOLLOWUP_SYSTEM, MOCK_QUESTION_SYSTEM, MOCK_SCORE_SYSTEM, fence
from app.llm.util import complete, extract_json, failure_text

router = APIRouter(prefix="/mock", dependencies=[Depends(require_auth)])


class QuestionIn(BaseModel):
    role: str = Field("", max_length=200)
    company: str = Field("", max_length=200)
    job_description: str = Field("", max_length=20000)
    kind: str = Field("mixed", pattern="^(mixed|behavioral|technical|coding|system_design)$")
    difficulty: str = Field("medium", pattern="^(easy|medium|hard)$")
    previous: list[str] = Field(default_factory=list, max_length=30)


class ScoreIn(BaseModel):
    question: str = Field(max_length=2000)
    answer: str = Field(max_length=10000)
    role: str = Field("", max_length=200)


@router.post("/question")
async def mock_question(body: QuestionIn, request: Request, cfg: Settings = Depends(get_cfg)) -> dict:
    prev = fence("\n".join(f"- {q}" for q in body.previous)) or "(none)"
    user = (
        f"Role: {body.role or 'n/a'} at {body.company or 'n/a'}. Type: {body.kind}. "
        f"Difficulty: {body.difficulty}.\n<job_description>\n{fence(body.job_description)}\n"
        f"</job_description>\nPrevious questions:\n{prev}"
    )
    text = await complete(request.app.state.llm_getter(), system=MOCK_QUESTION_SYSTEM, user=user,
                          model=cfg.fast_model, max_tokens=200)
    if not text:
        raise HTTPException(502, failure_text(request.app.state.llm_getter()))
    return {"question": text.strip()}


@router.post("/followup")
async def mock_followup(body: ScoreIn, request: Request, cfg: Settings = Depends(get_cfg)) -> dict:
    """One follow-up question that digs into what the candidate just said."""
    user = (f"Role: {body.role or 'n/a'}\n<question>\n{fence(body.question)}\n</question>\n"
            f"<answer>\n{fence(body.answer)}\n</answer>")
    text = await complete(request.app.state.llm_getter(), system=MOCK_FOLLOWUP_SYSTEM, user=user,
                          model=cfg.fast_model, max_tokens=120)
    if not text or not text.strip():
        raise HTTPException(502, failure_text(request.app.state.llm_getter()))
    return {"question": text.strip().splitlines()[0][:400]}


def _clamp(v: object) -> int:
    try:
        return max(1, min(5, int(v)))  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return 1


@router.post("/score")
async def mock_score(body: ScoreIn, request: Request, cfg: Settings = Depends(get_cfg)) -> dict:
    user = (f"Role: {body.role or 'n/a'}\n<question>\n{fence(body.question)}\n</question>\n"
            f"<answer>\n{fence(body.answer)}\n</answer>")
    text = await complete(request.app.state.llm_getter(), system=MOCK_SCORE_SYSTEM, user=user,
                          model=cfg.fast_model, max_tokens=400)
    obj = extract_json(text)
    if obj is None:
        raise HTTPException(502, failure_text(request.app.state.llm_getter()) if not text else "scoring unavailable")
    tips = obj.get("tips")
    return {
        "structure": _clamp(obj.get("structure")),
        "relevance": _clamp(obj.get("relevance")),
        "clarity": _clamp(obj.get("clarity")),
        "tips": [str(t)[:300] for t in tips][:3] if isinstance(tips, list) else [],
    }
