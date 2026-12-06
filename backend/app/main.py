"""FastAPI application entrypoint for LogSage AI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1 import analytics, anomalies, auth, incidents, logs, reports, uploads
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.db.database import Base, engine
from app.db.session import get_db
import app.models  # noqa: F401
from app.services.anomaly_service import get_ml_model_status

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    setup_logging(settings.LOG_LEVEL)
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    # Ensure directories exist
    _ = settings.upload_dir_path
    _ = settings.report_dir_path
    _ = settings.faiss_index_dir_path

    # Verify DB schema availability in non-test environments if desired
    if settings.ENVIRONMENT.lower() in ("development", "local"):
        try:
            Base.metadata.create_all(bind=engine)
        except Exception as exc:
            logger.warning("Skipping automatic table creation at startup: %s", exc)

    ml_ready, ml_msg = get_ml_model_status()
    logger.info("ML Status: %s (ready=%s)", ml_msg, ml_ready)
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        description="Intelligent Application Log Analyzer & Incident Investigation Platform",
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal error occurred."},
        )

    @app.get("/health", tags=["Health"])
    def health_check():
        ml_ready, ml_status = get_ml_model_status()
        return {
            "status": "healthy",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "ml_model_ready": ml_ready,
            "ml_status": ml_status,
            "llm_provider": settings.LLM_PROVIDER,
        }

    @app.get("/ready", tags=["Health"])
    def readiness_check(db: Session = Depends(get_db)):
        db_ok = False
        try:
            db.execute(text("SELECT 1"))
            db_ok = True
        except Exception as exc:
            logger.warning("Readiness database check failed: %s", exc)

        ml_ready, _ = get_ml_model_status()
        kb_ready = settings.knowledge_base_dir_path.exists()
        payload = {
            "status": "ready" if db_ok else "not_ready",
            "database": "connected" if db_ok else "unavailable",
            "ml_model_ready": ml_ready,
            "knowledge_base_ready": kb_ready,
        }
        if not db_ok:
            return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=payload)
        return payload

    api_prefix = "/api/v1"
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(uploads.router, prefix=api_prefix)
    app.include_router(logs.router, prefix=api_prefix)
    app.include_router(anomalies.router, prefix=api_prefix)
    app.include_router(incidents.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)
    app.include_router(reports.router, prefix=api_prefix)

    return app


app = create_app()
