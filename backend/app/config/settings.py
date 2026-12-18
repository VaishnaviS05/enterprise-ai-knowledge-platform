from typing import Literal

from pydantic import model_validator
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # ==========================
    # Database Configuration
    # ==========================
    DATABASE_HOST: str
    DATABASE_PORT: int
    DATABASE_NAME: str
    DATABASE_USER: str
    DATABASE_PASSWORD: str

    # ==========================
    # JWT Configuration
    # ==========================
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    # ==========================
    # Application Configuration
    # ==========================
    APP_NAME: str
    APP_VERSION: str
    DEBUG: bool

    # ==========================
    # AI and retrieval
    # ==========================
    AI_ENABLED: bool = False
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_MODEL: str = "gpt-4o-mini"
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    CHROMA_HOST: str | None = None
    CHROMA_PORT: int = 8000
    CHROMA_PERSIST_DIRECTORY: str = ".chroma"
    CHROMA_COLLECTION: str = "document_chunks"
    UPLOAD_DIRECTORY: str = "uploads"
    UPLOAD_STORAGE: str = "local"
    S3_BUCKET: str | None = None
    AWS_REGION: str = "us-east-1"
    AWS_ENDPOINT_URL: str | None = None

    # ==========================
    # Background jobs and email
    # ==========================
    PROCESSING_MODE: Literal["sync", "rq"] = "sync"
    REDIS_URL: str = "redis://localhost:6379/1"
    RQ_QUEUE_NAME: str = "document-processing"
    EMAIL_ENABLED: bool = False
    SMTP_HOST: str | None = None
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_STARTTLS: bool = True
    SMTP_USE_SSL: bool = False

    # ==========================
    # Web and security
    # ==========================
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1,testserver"
    RATE_LIMIT_DEFAULT: str = "120/minute"
    RATE_LIMIT_STORAGE_URI: str = "memory://"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def allowed_host_list(self) -> list[str]:
        return [host.strip() for host in self.ALLOWED_HOSTS.split(",") if host.strip()]

    @model_validator(mode="after")
    def validate_runtime_settings(self):
        if self.CHUNK_SIZE <= 0 or self.CHUNK_OVERLAP < 0:
            raise ValueError("Chunk size must be positive and overlap non-negative")
        if self.CHUNK_OVERLAP >= self.CHUNK_SIZE:
            raise ValueError("Chunk overlap must be smaller than chunk size")
        if self.UPLOAD_STORAGE.lower() not in {"local", "s3"}:
            raise ValueError("UPLOAD_STORAGE must be either 'local' or 's3'")
        if not self.DEBUG and len(self.SECRET_KEY) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters outside debug mode")
        if self.ALGORITHM not in {"HS256", "HS384", "HS512"}:
            raise ValueError("ALGORITHM must be a supported HMAC JWT algorithm")
        if self.EMAIL_ENABLED and not self.SMTP_HOST:
            raise ValueError("SMTP_HOST is required when EMAIL_ENABLED=true")
        if self.EMAIL_ENABLED and not self.SMTP_FROM_EMAIL:
            raise ValueError("SMTP_FROM_EMAIL is required when EMAIL_ENABLED=true")
        if bool(self.SMTP_USERNAME) != bool(self.SMTP_PASSWORD):
            raise ValueError("SMTP_USERNAME and SMTP_PASSWORD must be configured together")
        if self.SMTP_USE_STARTTLS and self.SMTP_USE_SSL:
            raise ValueError("SMTP_USE_STARTTLS and SMTP_USE_SSL cannot both be enabled")
        return self


settings = Settings()