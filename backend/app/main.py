from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from app.core.config import settings
from app.core.init_db import init_models, seed_initial_data
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.ingestion import router as ingestion_router
from app.api.v1.announcements import router as announcements_router
from app.api.v1.devices import router as devices_router
from app.api.v1.admin import router as admin_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.analytics import router as analytics_router
from app.core.database import get_db
from app.core.rate_limit import rate_limiter


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB schemas and seeds on startup
    await init_models()
    await seed_initial_data()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Intelligent College Announcement & Opportunity Management Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.ENVIRONMENT.lower() != "production" else None,
    redoc_url="/redoc" if settings.ENVIRONMENT.lower() != "production" else None,
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list if settings.ENVIRONMENT.lower() != "production" else settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Device-ID", "X-Device-Token", "X-Forwarded-For"],
)
app.middleware("http")(rate_limiter)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    if settings.ENVIRONMENT.lower() == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    return response

# Include Routers
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(users_router, prefix=settings.API_V1_PREFIX)
app.include_router(ingestion_router, prefix=settings.API_V1_PREFIX)
app.include_router(announcements_router, prefix=settings.API_V1_PREFIX)
app.include_router(devices_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)


@app.get("/", tags=["Health"])
async def service_root():
    """Provide a useful response when the backend base URL is opened in a browser."""
    return {
        "service": settings.PROJECT_NAME,
        "status": "healthy",
        "docs_url": "/docs",
        "api_health_url": f"{settings.API_V1_PREFIX}/health",
    }


@app.get("/health", tags=["Health"])
async def root_health():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0"
    }


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
async def api_health(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database unavailable") from exc
    return {
        "status": "healthy",
        "api_version": "v1",
        "database": "connected"
    }


@app.get("/ready", tags=["Health"])
async def readiness(db: AsyncSession = Depends(get_db)):
    """Readiness probe for cloud load balancers: verifies database reachability."""
    try:
        await db.execute(text("SELECT 1"))
        await db.execute(text("SELECT 1 FROM announcements LIMIT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is reachable but not ready.",
        ) from exc
    return {"status": "ready"}
