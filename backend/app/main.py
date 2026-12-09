from __future__ import annotations

import mimetypes
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    routes_billing,
    routes_documents,
    routes_mock,
    routes_resume,
    routes_sessions,
    routes_study,
    routes_vision,
)
from app.config import ConfigError, Settings, get_settings
from app.db.session import Database
from app.llm import make_llm
from app.protocol import ErrorMsg, Speaker
from app.stt import make_stt
from app.ws.stream import handle_stream

STATIC_M = Path(__file__).parent / "static" / "m"
mimetypes.add_type("application/manifest+json", ".webmanifest")
# The phone app is served by this same server: it may only talk to itself (and its own WebSocket).
MOBILE_CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self' ws: wss:; media-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    cfg.check_public_secret()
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

    @app.middleware("http")
    async def mobile_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        if request.url.path.startswith("/m"):
            response.headers["Content-Security-Policy"] = MOBILE_CSP
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
            if request.url.path.endswith("sw.js"):
                response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(ConfigError)
    async def config_error(_request: Request, exc: ConfigError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "stt": cfg.stt_provider, "llm": cfg.llm_provider}

    for r in (routes_sessions.router, routes_documents.router, routes_mock.router,
              routes_vision.router, routes_billing.router, routes_resume.router, routes_study.router):
        app.include_router(r)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        return RedirectResponse("/m/")

    if STATIC_M.is_dir():
        app.mount("/m", StaticFiles(directory=STATIC_M, html=True), name="mobile")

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
