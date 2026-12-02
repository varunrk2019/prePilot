from __future__ import annotations

from fastapi import FastAPI, Query, WebSocket

from app.config import Settings, get_settings
from app.llm import make_llm
from app.protocol import Speaker
from app.stt import make_stt
from app.ws.stream import handle_stream


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    app = FastAPI(title="PrepPilot")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "stt": cfg.stt_provider}

    @app.websocket("/ws/stream")
    async def stream(ws: WebSocket, speaker: Speaker = Query("interviewer")) -> None:
        await handle_stream(ws, speaker, make_stt(cfg), make_llm(cfg), cfg)

    return app


app = create_app()
