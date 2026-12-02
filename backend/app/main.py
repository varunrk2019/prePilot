from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    routes_billing,
    routes_documents,
    routes_mock,
    routes_resume,
    routes_sessions,
    routes_vision,
)
from app.config import ConfigError, Settings, get_settings
from app.db.session import Database
from app.llm import make_llm
from app.protocol import ErrorMsg, Speaker
from app.stt import make_stt
from app.ws.stream import handle_stream


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    db = Database(cfg.database_url)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        db.dispose()

    app = FastAPI(title="PrepPilot", lifespan=lifespan)
    app.state.cfg = cfg
    # The desktop UI calls this API from localhost (dev/preview) or file:// (Origin: null).
    # Auth is a bearer header, not cookies, so allowing only these local origins is safe.
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^(null|https?://(localhost|127\.0\.0\.1)(:\d+)?)$",
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.state.db = db
    llm_cache: dict[str, Any] = {}

    def llm_getter() -> Any:
        if "llm" not in llm_cache:
            llm_cache["llm"] = make_llm(cfg)
        return llm_cache["llm"]

    app.state.llm_getter = llm_getter

    @app.exception_handler(ConfigError)
    async def config_error(_request: Request, exc: ConfigError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "stt": cfg.stt_provider, "llm": cfg.llm_provider}

    for r in (routes_sessions.router, routes_documents.router, routes_mock.router,
              routes_vision.router, routes_billing.router, routes_resume.router):
        app.include_router(r)

    @app.websocket("/ws/stream")
    async def stream(
        ws: WebSocket,
        speaker: Speaker = Query("interviewer"),
        session_id: int | None = Query(None),
        token: str = Query(""),
    ) -> None:
        if not token or not secrets.compare_digest(token, cfg.app_secret):
            await ws.close(code=1008)
            return
        try:
            stt = make_stt(cfg)
            llm = llm_getter()
        except ConfigError as exc:
            # Accept first so the client can show WHY, instead of a bare failed connection.
            await ws.accept()
            await ws.send_text(ErrorMsg(message=str(exc)).model_dump_json())
            await ws.close(code=1011)
            return
        await handle_stream(ws, speaker, stt, llm, cfg, app.state.db, session_id)

    return app


app = create_app()
