from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .config import settings
from . import registry
from . import service as svc
from .routes import public_router, router
from .auth_routes import router as auth_router
from .deps import clear_session_cookie
from .errors import (
    AuthenticationError,
    ConflictError,
    NotAuthenticatedError,
    NotFoundError,
    RateLimitError,
    StorageError,
    ValidationError,
)

# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger("premium_todo")


# ============================================================
# APPLICATION LIFECYCLE
# ============================================================


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Initialize application infrastructure.

    The database used by the repositories must be initialized here.
    Fail startup if the database cannot be initialized.
    """

    logger.info("Starting %s...", settings.app_name)

    try:
        # Initialize the same database infrastructure
        # used by routes.py and the repository registry.
        registry.get_database()

        logger.info("Database initialized successfully.")

    except Exception:
        logger.exception("Application database initialization failed.")
        raise

    yield

    logger.info("Shutting down %s...", settings.app_name)


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    lifespan=lifespan,
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PATCH",
        "PUT",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Content-Type",
        "X-CSRF-Token",
    ],
    expose_headers=[
        "Content-Disposition",
    ],
)


# ============================================================
# ROUTER REGISTRATION
# ============================================================

# Public endpoints: health checks.
app.include_router(public_router)

# Authentication endpoints: signup, login, logout, session.
app.include_router(auth_router)

# Protected endpoints: lists, items, tasks, statistics, exports.
app.include_router(router)


# ============================================================
# APPLICATION ERROR HANDLING
# ============================================================


def _error(status: int, *, clear_cookie: bool = False):
    async def handler(request: Request, exc: Exception) -> JSONResponse:
        if status >= 500:
            logger.error("Application error: %s", exc)
        body = {"detail": str(exc)}
        field = getattr(exc, "field", None)
        if field:
            body["field"] = field
        headers = {}
        retry = getattr(exc, "retry_after", None)
        if status == 429 and retry:
            headers["Retry-After"] = str(retry)
        response = JSONResponse(status_code=status, content=body, headers=headers)
        if clear_cookie:
            clear_session_cookie(request, response)
        return response

    return handler


app.add_exception_handler(ValidationError, _error(422))
app.add_exception_handler(NotFoundError, _error(404))
app.add_exception_handler(ConflictError, _error(409))
app.add_exception_handler(NotAuthenticatedError, _error(401, clear_cookie=True))
app.add_exception_handler(AuthenticationError, _error(401))
app.add_exception_handler(RateLimitError, _error(429))
app.add_exception_handler(StorageError, _error(503))


# Existing application errors.
app.add_exception_handler(
    svc.ValidationError,
    _error(422),
)

app.add_exception_handler(
    svc.TaskNotFoundError,
    _error(404),
)

app.add_exception_handler(
    svc.TaskStorageError,
    _error(503),
)


# ============================================================
# REQUEST VALIDATION ERRORS
# ============================================================


@app.exception_handler(RequestValidationError)
async def invalid(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:

    first = (exc.errors() or [{}])[0]

    location = [
        str(part)
        for part in first.get("loc", [])
        if part not in ("body", "query", "path")
    ]

    body = {
        "detail": first.get(
            "msg",
            "Invalid input.",
        )
    }

    if location:
        body["field"] = location[-1]

    return JSONResponse(
        status_code=422,
        content=body,
    )
