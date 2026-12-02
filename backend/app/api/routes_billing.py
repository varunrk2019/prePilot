from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_cfg, get_db, require_auth
from app.billing.service import add_credits, balance_seconds, free_sessions_left
from app.config import Settings

router = APIRouter(prefix="/billing", dependencies=[Depends(require_auth)])


class GrantIn(BaseModel):
    minutes: int = Field(gt=0, le=10000)


@router.get("/status")
def status(db: Session = Depends(get_db), cfg: Settings = Depends(get_cfg)) -> dict:
    return {
        "free_sessions_left": free_sessions_left(db, cfg),
        "balance_minutes": round(balance_seconds(db) / 60, 1),
    }


@router.post("/grant")
def grant(body: GrantIn, db: Session = Depends(get_db), cfg: Settings = Depends(get_cfg)) -> dict:
    """Testing only (DEV_CREDIT_GRANTS=true). Real purchases need a payment provider (not wired)."""
    if not cfg.dev_credit_grants:
        raise HTTPException(403, "credit grants are disabled")
    return {"balance_minutes": round(add_credits(db, body.minutes, "dev grant") / 60, 1)}
