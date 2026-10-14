"""
Ilm AI - Main FastAPI Application Entry Point.

A RAG-based educational platform with quiz generation, learning plans,
and document processing capabilities.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.routes import (
    auth_router,
    chat_router,
    document_router,
    learning_router,
    profile_router,
    quiz_router,
    telegram_router,
    workspaces_router,
)
from app.services.document import (
    fail_stale_processing_documents,
    validate_document_storage,
)
from app.services.telegram_bot import reminder_scheduler, telegram_bot

# Application loggers have no handler of their own; without this, INFO records
# are dropped and only the interpreter's last-resort stderr handler is used.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
# HTTPX includes complete request URLs in its INFO messages. Several provider
# URLs embed credentials, so keep transport-level request logging out of the
# shared production log stream.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


# Create database tables (for development - use migrations in production)
def create_tables():
    """Create database tables from models (no pgvector required)."""
    Base.metadata.create_all(bind=engine)


def run_migrations():
    """Run Alembic migrations and fail startup if they cannot be applied."""
    import os
    import subprocess
    import sys

    # Determine the working directory for migrations
    # In Docker, app code is in /app; locally, use the backend directory
    migration_cwd = os.environ.get("MIGRATION_CWD", os.path.dirname(os.path.abspath(__file__)))

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        capture_output=True,
        text=True,
        cwd=migration_cwd,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Database migration failed: {result.stderr.strip()}")
    logger.info("Database migrations applied: %s", result.stdout.strip())


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    reminder_task = None

    # Startup
    validate_document_storage()
    if settings.is_development:
        create_tables()
    else:
        # Never attempt to repair a production schema with create_all: it cannot
        # safely represent migrations and can leave a partially upgraded schema.
        run_migrations()

    # Background document processing does not survive a restart; fail what it dropped.
    with SessionLocal() as db:
        stale = fail_stale_processing_documents(db)
    if stale:
        logger.warning("Marked %d interrupted document(s) as failed", stale)

    # Initialize Sentry if configured
    if settings.sentry_dsn and "your-sentry-dsn" not in settings.sentry_dsn:
        try:
            import sentry_sdk
            from sentry_sdk.integrations.fastapi import FastApiIntegration
            from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

            sentry_sdk.init(
                dsn=settings.sentry_dsn,
                environment=settings.sentry_environment,
                traces_sample_rate=settings.sentry_traces_sample_rate,
                integrations=[
                    FastApiIntegration(),
                    SqlalchemyIntegration(),
                ],
            )
        except Exception:
            # Error reporting is optional; the API must still start without it.
            logger.exception("Sentry initialization failed; error reporting is disabled")

    # Initialize Telegram bot and set webhook if configured
    if settings.telegram_bot_token:
        try:
            await telegram_bot.initialize()

            if settings.is_production and settings.telegram_webhook_url:
                # Production: Telegram pushes updates to our public webhook
                await telegram_bot.start_webhook(settings.telegram_webhook_url)
                logger.info("Telegram webhook registered")
            elif settings.is_development:
                # Development: poll for updates (Telegram cannot reach localhost)
                await telegram_bot.start_polling()
                logger.info("Telegram bot polling for updates (development)")

            reminder_task = asyncio.create_task(reminder_scheduler())
        except Exception:
            # The bot is optional; the API must still start when Telegram is down.
            logger.exception("Telegram bot initialization failed; the bot is disabled")

    logger.info("%s started in %s mode", settings.app_name, settings.app_env)

    yield

    # Shutdown
    if settings.telegram_bot_token:
        try:
            if reminder_task:
                reminder_task.cancel()
                try:
                    await reminder_task
                except asyncio.CancelledError:
                    pass
            if settings.is_development:
                await telegram_bot.stop_polling()
            else:
                await telegram_bot.stop_webhook()
        except Exception:
            logger.exception("Telegram bot shutdown failed")

    logger.info("%s shutting down", settings.app_name)


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="""
## Ilm AI - Intelligent Learning Management System

A comprehensive RAG-based educational platform featuring:

### 📚 Document Processing
- Upload and process documents (PDF, DOCX, TXT, MD)
- Automatic chunking and embedding generation
- Semantic search with pgvector

### 🧠 Quiz Generation
- AI-powered quiz generation from documents
- Multiple question types (MCQ, Short Answer, True/False, Fill-in-Blank)
- Adaptive difficulty scaling
- Detailed answer explanations with citations
- Quiz history and analytics

### 📈 Learning Plans
- Personalized learning plan generation
- Knowledge gap identification
- Progress tracking

### 💬 AI Chat
- RAG-based document Q&A
- Contextual conversations
- Source citations
    """,
    version="1.0.0",
    # The interactive schema is a development aid, not a public surface.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

# CORS Configuration.
# In development also allow any localhost / 127.0.0.1 port via regex, so the
# Next dev server works whether it lands on :3000, :3001, etc. Production stays
# locked to the explicit cors_origins list.
cors_kwargs = dict(
    allow_origins=(
        [settings.frontend_url.rstrip("/"), *settings.cors_origins_list]
        if settings.is_production
        else settings.cors_origins_list
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
if settings.is_development:
    # Dev: allow any localhost port so the Next dev server works on :3000/:3001/etc.
    # Staging is deployed publicly, so it keeps the explicit list like production.
    cors_kwargs["allow_origin_regex"] = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
app.add_middleware(CORSMiddleware, **cors_kwargs)

# Security Middleware (Production)
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_hosts_list,
    )


# Include routers
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(document_router, prefix=settings.api_v1_prefix)
app.include_router(chat_router, prefix=settings.api_v1_prefix)
app.include_router(quiz_router, prefix=settings.api_v1_prefix)
app.include_router(learning_router, prefix=settings.api_v1_prefix)
app.include_router(telegram_router, prefix=settings.api_v1_prefix)
app.include_router(profile_router, prefix=settings.api_v1_prefix)
app.include_router(workspaces_router, prefix=settings.api_v1_prefix)


# === Health Check ===


@app.get("/health/live", tags=["Health"])
async def liveness_check():
    """Process liveness check. Does not probe dependencies."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": "1.0.0",
        "environment": settings.app_env,
    }


@app.get("/health/ready", tags=["Health"])
async def readiness_check():
    """Readiness check for dependencies required to serve API traffic."""
    checks = {"database": "unavailable", "redis": "optional"}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        logger.exception("Database readiness check failed")

    if settings.redis_url:
        try:
            import redis

            client = redis.Redis.from_url(
                settings.redis_url, socket_connect_timeout=1, socket_timeout=1
            )
            checks["redis"] = "ok" if client.ping() else "unavailable"
        except Exception:
            checks["redis"] = "unavailable"

    ready = checks["database"] == "ok"
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "ready" if ready else "not_ready", "checks": checks},
    )


@app.get("/health", tags=["Health"], include_in_schema=False)
async def health_check():
    """Backward-compatible liveness endpoint."""
    return await liveness_check()


# === Root Endpoint ===


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    api_info = {
        "name": settings.app_name,
        "description": "Intelligent Learning Management System",
        "version": "1.0.0",
        "health": "/health",
        "api_v1": settings.api_v1_prefix,
    }
    if not settings.is_production:
        api_info.update({"docs": "/docs", "redoc": "/redoc"})
    return api_info


# === Error Handlers ===


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Handle 404 errors with proper JSON response."""
    return JSONResponse(
        status_code=404,
        content={
            "detail": "Resource not found",
            # Path only: query strings can carry tokens (e.g. reset links).
            "path": request.url.path,
            "method": request.method,
        },
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    """Handle 500 errors with proper JSON response."""
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred",
            # Path only: query strings can carry tokens (e.g. reset links).
            "path": request.url.path,
            "method": request.method,
        },
    )


@app.exception_handler(405)
async def method_not_allowed_handler(request: Request, exc):
    """Handle 405 Method Not Allowed errors."""
    return JSONResponse(
        status_code=405,
        content={
            "detail": "Method not allowed",
            # Path only: query strings can carry tokens (e.g. reset links).
            "path": request.url.path,
            "method": request.method,
        },
    )


# === Main Entry Point ===


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.is_development,
        log_level="info" if settings.is_development else "warning",
    )
