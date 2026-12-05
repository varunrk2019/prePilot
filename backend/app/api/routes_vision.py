from __future__ import annotations

import base64
import binascii

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import get_cfg, require_auth
from app.config import Settings
from app.llm.prompts import VISION_SYSTEM
from app.llm.util import complete, failure_text

router = APIRouter(prefix="/vision", dependencies=[Depends(require_auth)])
MAX_IMAGE_B64 = 8 * 1024 * 1024


class VisionIn(BaseModel):
    image_b64: str = Field(max_length=MAX_IMAGE_B64)
    media_type: str = Field("image/png", pattern="^image/(png|jpeg|webp)$")
    language: str = Field("Python", max_length=40)


@router.post("/answer")
async def vision_answer(body: VisionIn, request: Request, cfg: Settings = Depends(get_cfg)) -> dict:
    try:
        base64.b64decode(body.image_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(400, "image_b64 is not valid base64") from exc
    text = await complete(
        request.app.state.llm_getter(), system=VISION_SYSTEM,
        user=f"Preferred language for code: {body.language}. Answer the question shown.",
        model=cfg.strong_model, max_tokens=cfg.llm_max_tokens * 2,
        image_b64=body.image_b64, image_media_type=body.media_type,
    )
    if not text:
        raise HTTPException(502, failure_text(request.app.state.llm_getter()))
    return {"text": text}
