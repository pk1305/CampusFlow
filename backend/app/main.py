from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.routers import admin, auth, catalog, operations, requests as req_router

logger = logging.getLogger("campusflow")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure schema exists for frictionless local development
    Base.metadata.create_all(bind=engine)
    if settings.SEED_DEMO_DATA and settings.APP_ENV != "testing":
        from app.seed import seed_database

        db = SessionLocal()
        try:
            seed_database(db)
        except Exception as exc:
            logger.exception("Seed check failed: %s", exc)
        finally:
            db.close()
    yield


app = FastAPI(
    title="CampusFlow API",
    description="Your Campus, Simplified — Institutional Document Request, Approval & Tracking API.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "error": True},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Something unexpected happened on our side. Please try again in a moment.",
            "error": True,
        },
    )


@app.get("/api/v1/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "storage_backend": settings.STORAGE_BACKEND,
        "email_backend": settings.EMAIL_BACKEND,
    }


API_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(catalog.router, prefix=API_PREFIX)
app.include_router(req_router.router, prefix=API_PREFIX)
app.include_router(operations.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)
