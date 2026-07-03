"""
Application configuration module.
Loads environment variables and provides typed configuration access.
"""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="Ilm AI", description="Application name")
    app_env: str = Field(default="development", description="Application environment")
    app_debug: bool = Field(default=False, description="Debug mode")
    secret_key: str = Field(..., description="Application secret key")
    frontend_url: str = Field(default="http://localhost:3000")
    backend_url: str = Field(default="http://localhost:8000")
    api_v1_prefix: str = "/api/v1"

    # Database
    database_url: str = Field(..., description="PostgreSQL connection URL")
    database_pool_size: int = Field(default=20, ge=5, le=100)
    database_max_overflow: int = Field(default=10, ge=0, le=50)

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0")
    redis_cache_ttl: int = Field(default=3600, ge=60)

    # AI Provider (gemini or openai) — both speak the
    # OpenAI-compatible chat/completions + embeddings API.
    ai_provider: str = Field(default="gemini", description="AI provider: gemini or openai")
    gemini_api_key: Optional[str] = Field(default=None, description="Google Gemini API key")
    gemini_model: str = Field(default="gemini-2.5-flash", description="Gemini chat model")
    gemini_embedding_model: str = Field(
        default="gemini-embedding-001", description="Gemini embedding model"
    )
    openai_api_key: Optional[str] = Field(default=None, description="OpenAI API key")
    openai_model: str = Field(default="gpt-4o-mini")

    # Embedding Model
    openai_embedding_model: str = Field(default="text-embedding-3-small")
    openai_max_tokens: int = Field(default=4000, ge=100, le=8000)
    openai_temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # Vector Database (pgvector)
    vector_dimension: int = Field(default=768, description="Embedding dimension")
    vector_index_type: str = Field(default="ivfflat")
    vector_lists: int = Field(default=100)

    # Authentication
    jwt_secret_key: str = Field(..., description="JWT signing key")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=30, ge=1)
    jwt_refresh_token_expire_days: int = Field(default=7, ge=1)
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None

    # Storage (S3/Supabase)
    storage_type: str = Field(default="s3", description="Storage provider: s3 or supabase")
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_s3_bucket_name: Optional[str] = None
    aws_region: str = Field(default="us-east-1")
    supabase_url: Optional[str] = None
    supabase_key: Optional[str] = None

    # Telegram Bot
    telegram_bot_token: Optional[str] = None
    telegram_webhook_url: Optional[str] = None

    # Stripe
    stripe_secret_key: Optional[str] = None
    stripe_publishable_key: Optional[str] = None
    stripe_webhook_secret: Optional[str] = None
    stripe_premium_price_id: Optional[str] = None

    # Sentry
    sentry_dsn: Optional[str] = None
    sentry_environment: str = Field(default="development")
    sentry_traces_sample_rate: float = Field(default=0.1, ge=0.0, le=1.0)

    # Email
    smtp_host: Optional[str] = None
    smtp_port: int = Field(default=587)
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None

    # Rate Limiting
    rate_limit_per_minute: int = Field(default=60, ge=1)
    rate_limit_burst: int = Field(default=100, ge=1)

    # CORS
    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    # Trusted hosts (production) — comma-separated; "*" allows any host
    allowed_hosts: str = Field(default="api.ilm-ai.com,localhost,127.0.0.1")

    # File Upload
    upload_dir: str = Field(default="./uploads", description="Directory for uploaded files")
    max_file_size_mb: int = Field(default=50, ge=1, le=500)
    allowed_file_types: str = Field(default="pdf,docx,txt,md")
    max_audio_size_mb: int = Field(
        default=15, ge=1, le=50, description="Max voice message upload size"
    )

    # Free tier — while False, every user gets full (premium) access.
    # Flip to True later to enforce the 3 quizzes/day + 5 documents free limits.
    enforce_free_tier: bool = Field(default=False)

    # Quiz System
    quiz_default_difficulty: str = Field(default="medium")
    quiz_questions_per_session: int = Field(default=5, ge=1, le=20)
    quiz_time_limit_minutes: int = Field(default=30, ge=5, le=120)

    # Learning Plan
    learning_plan_default_days: int = Field(default=30, ge=7, le=365)
    learning_plan_min_hours_per_day: float = Field(default=1.0, ge=0.5)
    learning_plan_max_hours_per_day: float = Field(default=4.0, le=12.0)

    # --- AI provider resolution (single source of truth for all services) ---

    @property
    def ai_api_base(self) -> str:
        """OpenAI-compatible API base URL for the configured provider."""
        if self.ai_provider == "openai":
            return "https://api.openai.com/v1"
        return "https://generativelanguage.googleapis.com/v1beta/openai"

    @property
    def ai_api_key(self) -> Optional[str]:
        """API key for the configured provider."""
        if self.ai_provider == "openai":
            return self.openai_api_key
        return self.gemini_api_key

    @property
    def ai_chat_model(self) -> str:
        """Chat model for the configured provider."""
        if self.ai_provider == "openai":
            return self.openai_model
        return self.gemini_model

    @property
    def ai_embedding_model(self) -> str:
        """Embedding model for the configured provider."""
        if self.ai_provider == "openai":
            return self.openai_embedding_model
        return self.gemini_embedding_model

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def allowed_hosts_list(self) -> List[str]:
        """Parse trusted hosts from comma-separated string."""
        return [host.strip() for host in self.allowed_hosts.split(",")]

    @property
    def allowed_file_types_list(self) -> List[str]:
        """Parse allowed file types from comma-separated string."""
        return [ext.strip().lower() for ext in self.allowed_file_types.split(",")]

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.app_env.lower() == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_env.lower() == "production"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Convenience access
settings = get_settings()
