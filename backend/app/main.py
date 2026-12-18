from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import text
from redis import Redis
from redis.exceptions import RedisError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.analytics import router as analytics_router
from app.api.audit import router as audit_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.notifications import router as notifications_router
from app.api.search import router as search_router
from app.api.summaries import router as summaries_router
from app.api.users import router as users_router
from app.api.documents import router as documents_router
from app.config.settings import settings
from app.database.connection import engine
from app.security import limiter


app = FastAPI(
    title="Enterprise AI Knowledge Management Platform",
    version="1.0.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_host_list or ["localhost", "127.0.0.1"],
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(search_router)
app.include_router(documents_router)
app.include_router(chat_router)
app.include_router(summaries_router)
app.include_router(analytics_router)
app.include_router(audit_router)
app.include_router(notifications_router)


@app.get("/")
def root():
    return {
        "message": "Enterprise AI Knowledge Management Platform API"
    }


@app.middleware("http")
async def apply_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not settings.DEBUG and request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.get("/health/live", tags=["Health"])
def liveness():
    return {"status": "ok"}


@app.get("/health/features", tags=["Health"])
def feature_status():
    return {
        "chat_enabled": settings.AI_ENABLED and bool(settings.OPENAI_API_KEY),
        "embedding_model": settings.EMBEDDING_MODEL,
        "llm_model": settings.LLM_MODEL,
    }


@app.get("/health/ready", tags=["Health"])
def readiness():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    services = {"database": "ok"}
    if settings.PROCESSING_MODE == "rq":
        try:
            Redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=1,
                socket_timeout=1,
            ).ping()
        except RedisError as error:
            raise HTTPException(
                status_code=503,
                detail="Document processing queue is unavailable",
            ) from error
        services["queue"] = "ok"
    return {"status": "ready", **services}