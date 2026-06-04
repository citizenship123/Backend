"""
Ilm AI - Main FastAPI Application Entry Point.

A RAG-based educational platform with quiz generation, learning plans,
and document processing capabilities.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import Base, engine, get_db
from app.routes import (
    auth_router,
    chat_router,
    document_router,
    learning_router,
    quiz_router,
    telegram_router,
)
from app.services.telegram_bot import reminder_scheduler, telegram_bot


# Create database tables (for development - use migrations in production)
def create_tables():
    """Create database tables from models (no pgvector required)."""
    Base.metadata.create_all(bind=engine)


def run_migrations():
    """Run Alembic migrations (production)."""
    import subprocess
    import sys
    import os
    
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
        print(f"Migration failed (cwd={migration_cwd}): {result.stderr}")
    else:
        print(f"Migrations applied: {result.stdout.strip()}")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler."""
    # Startup
    if settings.is_development:
        create_tables()
    else:
        # Always run migrations in production
        run_migrations()
    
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
        except Exception as e:
            print(f"⚠️ Sentry initialization failed: {e}")
    
    # Initialize Telegram bot and set webhook if configured
    if settings.telegram_bot_token:
        try:
            await telegram_bot.initialize()
            
            # Set webhook in production
            if settings.is_production and settings.telegram_webhook_url:
                await telegram_bot.start_webhook(settings.telegram_webhook_url)
                print(f"🤖 Telegram webhook set to: {settings.telegram_webhook_url}")
            
            print("🤖 Telegram bot initialized")
        except Exception as e:
            print(f"⚠️ Telegram bot initialization failed: {e}")
    
    print(f"🚀 {settings.app_name} started in {settings.app_env} mode")
    
    yield
    
    # Shutdown
    if settings.telegram_bot_token:
        try:
            await telegram_bot.stop_webhook()
        except Exception:
            pass
    
    print(f"👋 {settings.app_name} shutting down")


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
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security Middleware (Production)
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["api.ilm-ai.com", "localhost", "127.0.0.1"],
    )


# Include routers
app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(document_router, prefix=settings.api_v1_prefix)
app.include_router(chat_router, prefix=settings.api_v1_prefix)
app.include_router(quiz_router, prefix=settings.api_v1_prefix)
app.include_router(learning_router, prefix=settings.api_v1_prefix)
app.include_router(telegram_router, prefix=settings.api_v1_prefix)


# === Health Check ===


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": "1.0.0",
        "environment": settings.app_env,
    }


# === Root Endpoint ===


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "description": "Intelligent Learning Management System",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
        "api_v1": settings.api_v1_prefix,
    }


# === Error Handlers ===


@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    """Handle 404 errors with proper JSON response."""
    return JSONResponse(
        status_code=404,
        content={
            "detail": "Resource not found",
            "path": str(request.url),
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
            "path": str(request.url),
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
            "path": str(request.url),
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