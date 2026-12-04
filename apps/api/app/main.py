from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.ratelimit import limiter
from app.routers import health
from app.routers.admin import api_keys as admin_api_keys
from app.routers.admin import auth as admin_auth
from app.routers.admin import blog as admin_blog
from app.routers.admin import bookings as admin_bookings
from app.routers.admin import calendar as admin_calendar
from app.routers.admin import catalog as admin_catalog
from app.routers.admin import content as admin_content
from app.routers.admin import instagram as admin_instagram
from app.routers.admin import lessons as admin_lessons
from app.routers.admin import locations as admin_locations
from app.routers.admin import media as admin_media
from app.routers.admin import notifications as admin_notifications
from app.routers.admin import refunds as admin_refunds
from app.routers.admin import reports as admin_reports
from app.routers.admin import translations as admin_translations
from app.routers.admin import users as admin_users
from app.routers.admin import vouchers as admin_vouchers
from app.routers.agent import api as agent_api
from app.routers.public import (
    availability,
    bookings,
    catalog,
    content,
    enquiries,
    instagram,
)
from app.routers.public import blog as public_blog
from app.routers.public import locations as public_locations
from app.routers.public import referrals as public_referrals
from app.routers.public import student as public_student
from app.routers.public import translations as public_translations
from app.routers.webhooks import razorpay

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging(settings.is_production)
    yield


app = FastAPI(
    title="Divi's Glow Studio API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


app.include_router(health.router)
app.include_router(admin_auth.router, prefix="/api/v1")
app.include_router(admin_media.router, prefix="/api/v1")
app.include_router(admin_instagram.router, prefix="/api/v1")
app.include_router(admin_bookings.router, prefix="/api/v1")
app.include_router(admin_calendar.router, prefix="/api/v1")
app.include_router(admin_catalog.router, prefix="/api/v1")
app.include_router(admin_content.router, prefix="/api/v1")
app.include_router(admin_users.router, prefix="/api/v1")
app.include_router(admin_refunds.router, prefix="/api/v1")
app.include_router(admin_reports.router, prefix="/api/v1")
app.include_router(admin_locations.router, prefix="/api/v1")
app.include_router(admin_blog.router, prefix="/api/v1")
app.include_router(admin_lessons.router, prefix="/api/v1")
app.include_router(admin_translations.router, prefix="/api/v1")
app.include_router(admin_vouchers.router, prefix="/api/v1")
app.include_router(admin_api_keys.router, prefix="/api/v1")
app.include_router(agent_api.router)
app.include_router(admin_notifications.router, prefix="/api/v1")
app.include_router(enquiries.router, prefix="/api/v1")
app.include_router(catalog.router, prefix="/api/v1")
app.include_router(content.router, prefix="/api/v1")
app.include_router(instagram.router, prefix="/api/v1")
app.include_router(public_locations.router, prefix="/api/v1")
app.include_router(public_blog.router, prefix="/api/v1")
app.include_router(public_student.router, prefix="/api/v1")
app.include_router(public_translations.router, prefix="/api/v1")
app.include_router(public_referrals.router, prefix="/api/v1")
app.include_router(availability.router, prefix="/api/v1")
app.include_router(bookings.router, prefix="/api/v1")
app.include_router(razorpay.router, prefix="/api/v1")
