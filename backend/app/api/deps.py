from __future__ import annotations

import secrets
from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import Settings


def get_cfg(request: Request) -> Settings:
    return request.app.state.cfg  # type: ignore[no-any-return]


def require_auth(
    authorization: str | None = Header(default=None), cfg: Settings = Depends(get_cfg)
) -> None:
    token = (authorization or "").removeprefix("Bearer ").strip()
    if not token or not secrets.compare_digest(token, cfg.app_secret):
        raise HTTPException(status_code=401, detail="invalid or missing token")


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.db.session() as db:
        yield db
