from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import CreditLedger, SessionRow


def balance_seconds(db: Session) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(CreditLedger.seconds_delta), 0))) or 0)


def free_sessions_left(db: Session, cfg: Settings) -> int:
    started = int(db.scalar(select(func.count()).select_from(SessionRow)
                            .where(SessionRow.started_at.is_not(None))) or 0)
    return max(0, cfg.free_sessions - started)


def start_session(db: Session, cfg: Settings, session_id: int) -> tuple[bool, str]:
    """Gate a session start. Free sessions first; afterwards a positive credit balance is needed."""
    row = db.get(SessionRow, session_id)
    if row is None:
        return False, "unknown session"
    if row.started_at is None:
        if free_sessions_left(db, cfg) > 0:
            row.is_free = True
        elif balance_seconds(db) <= 0:
            return False, "free sessions used up: add credits to continue"
        row.started_at = datetime.now(UTC)
        return True, ""
    if row.is_free or balance_seconds(db) > 0:
        return True, ""
    return False, "no credits left: add credits to continue"


def record_usage(db: Session, session_id: int, seconds: int) -> None:
    row = db.get(SessionRow, session_id)
    if row is None or seconds <= 0:
        return
    row.seconds_used += seconds
    if not row.is_free:
        db.add(CreditLedger(seconds_delta=-seconds, reason=f"session {session_id}"))


def add_credits(db: Session, minutes: int, reason: str) -> int:
    db.add(CreditLedger(seconds_delta=minutes * 60, reason=reason))
    db.flush()
    return balance_seconds(db)
