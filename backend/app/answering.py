"""One-shot answers (study cards, practice model answers) through the same building blocks as the
live stream: résumé retrieval, curated reference notes, interview-voice prompts, fast-model fallback
and the invented-claims check."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.db.session import Database
from app.detect.question import detect_question
from app.knowledge.library import notes_for
from app.llm.base import LlmClient
from app.llm.errors import RETRYABLE
from app.llm.grounding import ABOUT_YOU, unsupported_claims
from app.llm.prompts import SessionContext, build_system_prompt, build_user_prompt, pick_model
from app.llm.util import failure_text
from app.rag.service import retrieve_context


@dataclass
class AnswerResult:
    text: str
    qtype: str
    model: str
    warning: dict | None
    error: str | None


def resolve_qtype(question: str, given: str | None) -> str:
    if given:
        return given
    found = detect_question(question)
    return found.question_type if found and found.question_type != "small_talk" else "technical"


async def answer_question(
    llm: LlmClient, cfg: Settings, db: Database, *, question: str, qtype: str | None = None,
    style: str = "spoken", role: str = "", company: str = "", job_description: str = "",
) -> AnswerResult:
    qt = resolve_qtype(question, qtype)
    ctx = SessionContext(role=role, company=company, job_description=job_description)
    if style in ("spoken", "concise", "star", "natural", "detailed"):
        ctx.style = style  # type: ignore[assignment]
    with db.session() as s:
        ctx.retrieved = retrieve_context(s, None, question)
    if qt not in ("behavioral", "small_talk"):
        ctx.notes = [f"{c.title}:\n{c.body}" for c in notes_for(question, k=2, qtype=qt)]
    ctx.add_turn("interviewer", question)
    system, user = build_system_prompt(ctx, qt), build_user_prompt(ctx, question)  # type: ignore[arg-type]

    model = pick_model(qt, cfg.fast_model, cfg.strong_model)  # type: ignore[arg-type]
    attempts = [model] if model == cfg.fast_model else [model, cfg.fast_model]
    parts: list[str] = []
    used = model
    for attempt in attempts:
        used = attempt
        async for tok in llm.stream(system=system, user=user, model=attempt, max_tokens=cfg.llm_max_tokens):
            parts.append(tok)
        if parts or getattr(llm, "last_error", None) not in RETRYABLE:
            break
    text = "".join(parts).strip()
    if not text:
        return AnswerResult("", qt, used, None, failure_text(llm))

    warning = None
    if qt == "behavioral" or ABOUT_YOU.search(question):
        sources = [s for s in [*ctx.retrieved, job_description] if s.strip()]
        if not sources:
            warning = {"claims": [], "note": "No résumé loaded: this example is made up. Use a real one of your own."}
        else:
            claims = unsupported_claims(text, sources, question)
            if claims:
                warning = {"claims": claims[:8],
                           "note": "Not found in your résumé or job description. Check before saying."}
    return AnswerResult(text, qt, used, warning, None)
