"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.api.approvals import router as approvals_router
from app.api.audit import router as audit_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.catalog import router as catalog_router
from app.api.connectors import router as connectors_router
from app.api.dashboard import router as dashboard_router
from app.api.disruptions import router as disruptions_router
from app.api.incidents import router as incidents_router
from app.api.network import router as network_router
from app.api.notifications import router as notifications_router
from app.api.org import router as org_router
from app.api.simulation import router as simulation_router
from app.config import settings
from app.db import SessionLocal, init_db
from app.errors import AppError
from app.identity import ensure_identity
from app.llm import LLMError
from app.llm import ping as ping_llm
from app.logging import configure_logging
from app.models import Customer
from app.schemas import HealthResponse, LLMPingResponse, LLMStatusResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.log_level)
    # Tests and the local SQLite demo still bootstrap their temporary schema.
    # PostgreSQL schemas are managed explicitly with Alembic.
    if settings.resolved_database_url.startswith("sqlite"):
        init_db()
    with SessionLocal() as session:
        if settings.seed_on_start:
            from app.seed import seed_database

            seed_database(session, force=False)
        else:
            ensure_identity(session)
        session.commit()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Reroute.ai Control Tower API",
        description="Supply Chain Disruption Control Agent.",
        version="0.9.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex_value,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def add_request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid4().hex[:16]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {"code": exc.code, "message": exc.message, "extra": exc.extra}
            },
        )

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        customer_count = 0
        try:
            with SessionLocal() as session:
                customer_count = (
                    session.scalar(select(func.count()).select_from(Customer)) or 0
                )
        except OperationalError:
            customer_count = 0
        db_kind = (
            "postgres" if "postgres" in settings.resolved_database_url else "sqlite"
        )
        return HealthResponse(
            status="ok",
            env=settings.app_env,
            database=db_kind,
            llm_provider=settings.llm_provider,
            llm_configured=settings.llm_configured,
            llm_model=settings.active_llm_model,
            seeded=customer_count > 0,
            auth_required=settings.auth_required,
        )

    @app.get("/ready", tags=["system"])
    def ready() -> dict:
        try:
            with SessionLocal() as session:
                session.scalar(select(func.count()).select_from(Customer))
        except OperationalError:
            return {"status": "not_ready"}
        return {"status": "ready"}

    @app.get("/api/llm/status", response_model=LLMStatusResponse, tags=["llm"])
    def llm_status() -> LLMStatusResponse:
        return LLMStatusResponse(
            provider=settings.llm_provider,
            configured=settings.llm_configured,
            model=settings.active_llm_model,
        )

    @app.post("/api/llm/ping", response_model=LLMPingResponse, tags=["llm"])
    def llm_ping() -> LLMPingResponse:
        try:
            result = ping_llm()
            return LLMPingResponse(**result)
        except LLMError as exc:
            return LLMPingResponse(
                ok=False,
                provider=settings.llm_provider,
                model=settings.active_llm_model,
                error=str(exc),
            )

    app.include_router(auth_router)
    app.include_router(chat_router)
    app.include_router(org_router)
    app.include_router(connectors_router)
    app.include_router(notifications_router)
    app.include_router(network_router)
    app.include_router(disruptions_router)
    app.include_router(incidents_router)
    app.include_router(dashboard_router)
    app.include_router(simulation_router)
    app.include_router(audit_router)
    app.include_router(approvals_router)
    app.include_router(catalog_router)
    return app


app = create_app()
