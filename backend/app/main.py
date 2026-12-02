from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import service as svc
from .config import settings
from .routes import router

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        svc.get_service()  # creates the database file and schema at start-up
    except svc.TaskStorageError:
        # Don't take the whole app down: requests will return a clear 503 JSON error instead.
        logging.getLogger("premium_todo").exception("database unavailable at start-up")
    yield


app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


def _error(status: int):
    async def handler(_: Request, exc: svc.TaskError) -> JSONResponse:
        return JSONResponse(status_code=status, content={"detail": str(exc)})

    return handler


app.add_exception_handler(svc.ValidationError, _error(422))
app.add_exception_handler(svc.TaskNotFoundError, _error(404))
app.add_exception_handler(svc.TaskStorageError, _error(503))