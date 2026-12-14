"""FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import (
    auth,
    caregivers,
    claim_pack,
    claims,
    demo,
    documents,
    policy,
    processing,
    system,
    voice,
)
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(
    title="Sahaara API",
    description=(
        "Voice-first claim companion for health-insurance reimbursement.\n\n"
        "Sahaara prepares and organises claims for human review. It never submits a claim "
        "and never guarantees insurer approval."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {"msg": "Invalid request"}
    return JSONResponse(
        status_code=422,
        content={
            "detail": first.get("msg", "Invalid request"),
            "errors": [
                {"field": ".".join(str(p) for p in err.get("loc", [])), "message": err.get("msg")}
                for err in exc.errors()
            ],
        },
    )


@app.get("/health", tags=["health"])
def health() -> dict:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_ok = True
    except Exception:  # noqa: BLE001
        database_ok = False
    return {
        "status": "ok" if database_ok else "degraded",
        "database": "connected" if database_ok else "unavailable",
        "engine": "sqlite" if settings.is_sqlite else "postgresql",
        "version": "1.0.0",
    }


for router in (
    auth.router,
    claims.router,
    voice.router,
    documents.router,
    processing.router,
    policy.router,
    caregivers.router,
    claim_pack.router,
    system.router,
    demo.router,
):
    app.include_router(router, prefix=settings.API_PREFIX)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    if not settings.is_sqlite:
        try:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                        "auth_provider VARCHAR(20) NOT NULL DEFAULT 'demo'"
                    )
                )
                conn.execute(
                    text(
                        "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                        "google_sub VARCHAR(255)"
                    )
                )
                conn.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS "
                        "ix_users_google_sub ON users (google_sub)"
                    )
                )
        except Exception:  # noqa: BLE001
            logging.getLogger("sahaara").exception("Startup schema compatibility check failed")
    if settings.APP_ENV != "test":
        try:
            from app.db.session import SessionLocal
            from app.scripts.seed import ensure_seeded, restore_missing_documents

            with SessionLocal() as db:
                ensure_seeded(db)
                restore_missing_documents(db)
        except Exception:  # noqa: BLE001
            logging.getLogger("sahaara").exception("Startup seed/restore failed")
