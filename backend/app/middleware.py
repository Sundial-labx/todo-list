"""One pure-ASGI middleware for the whole API:

* request id (``X-Request-ID``) and one access-log line per request (path only, never the query
  string, which can hold search text);
* cross-site request protection for cookie-authenticated writes (Origin / Referer / Fetch-Metadata
  check) on top of the SameSite=Lax cookie;
* request-body size limit (413), enforced on Content-Length AND while streaming;
* security response headers, and ``Cache-Control: no-store`` on API responses.

Install it last (``middleware.install(app, origins)``) so it wraps CORS and everything else.
Errors raised outside the middleware stack (Starlette's catch-all 500 handler) do not pass through
here and so miss these headers; that response carries no user data.
"""

from __future__ import annotations

import logging
import os
import re
import time
import uuid
from typing import Any, Iterable, List, Optional, Set
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("premium_todo.access")

__all__ = ["SecurityMiddleware", "install"]

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_REQUEST_ID_RE = re.compile(r"[A-Za-z0-9._-]{8,64}")
_DOC_PATHS = (
    "/docs",
    "/redoc",
    "/openapi.json",
)  # Swagger UI loads scripts, so no strict CSP there


def _int_env(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def _origin_of(url: str) -> Optional[str]:
    """``scheme://host[:port]`` of a URL, lower-cased, or None if it has no usable origin."""
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if not parts.scheme or not parts.netloc:
        return None
    return f"{parts.scheme}://{parts.netloc}".lower()


class _BodyTooLarge(Exception):
    pass


class SecurityMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        allowed_origins: Iterable[str] = (),
        max_body_bytes: Optional[int] = None,
    ) -> None:
        self.app = app
        # "*" is never honoured: this API uses cookies
        self.allowed: Set[str] = {
            o for o in (_origin_of(x) for x in allowed_origins if x and x != "*") if o
        }
        self.max_body = max_body_bytes or _int_env("MAX_BODY_BYTES", 256 * 1024)

    # -- request checks ---------------------------------------------------------
    @staticmethod
    def _own_origin(headers: Headers, scope: Scope) -> Optional[str]:
        host = headers.get("host")
        if not host:
            return None
        proto = headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        return f"{proto or scope.get('scheme', 'http')}://{host}".lower()

    def _same_site_ok(self, headers: Headers, scope: Scope) -> bool:
        """Allow a write only if it comes from this server's own origin or a configured one.

        Browsers always send Origin on cross-origin writes, and an attacking page cannot change it.
        Without Origin we fall back to Referer; with neither the caller is not a browser page
        (curl, a server, a mobile app), unless Fetch-Metadata says it is cross-site.
        """
        own = self._own_origin(headers, scope)
        origin = headers.get("origin")
        if origin is not None:
            candidate = _origin_of(origin)  # "null" -> None -> rejected
        else:
            referer = headers.get("referer")
            candidate = _origin_of(referer) if referer else None
            if candidate is None:
                return headers.get("sec-fetch-site", "").lower() != "cross-site"
        return candidate is not None and (candidate == own or candidate in self.allowed)

    # -- response headers -------------------------------------------------------
    @staticmethod
    def _decorate(message: Message, path: str, secure: bool, request_id: str) -> None:
        headers = MutableHeaders(scope=message)
        headers.setdefault("X-Content-Type-Options", "nosniff")
        headers.setdefault("X-Frame-Options", "DENY")
        headers.setdefault("Referrer-Policy", "no-referrer")
        headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"
        )
        headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        headers["X-Request-ID"] = request_id
        if secure:
            headers.setdefault(
                "Strict-Transport-Security", "max-age=63072000; includeSubDomains"
            )
        if path.startswith("/api"):
            headers.setdefault("Cache-Control", "no-store")
            headers.setdefault(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            )

    # -- ASGI -------------------------------------------------------------------
    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        headers = Headers(scope=scope)
        method: str = scope["method"]
        path: str = scope["path"]
        incoming_id = headers.get("x-request-id", "")
        request_id = (
            incoming_id if _REQUEST_ID_RE.fullmatch(incoming_id) else uuid.uuid4().hex
        )
        scope.setdefault("state", {})["request_id"] = request_id
        proto = headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        secure = (proto or scope.get("scheme", "http")) == "https"
        state: dict[str, Any] = {"status": 500, "started": False}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                state["status"] = message["status"]
                state["started"] = True
                if not any(path == p or path.startswith(p + "/") for p in _DOC_PATHS):
                    self._decorate(message, path, secure, request_id)
                else:
                    MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        async def reject(status: int, detail: str) -> None:
            await JSONResponse({"detail": detail}, status_code=status)(
                scope, receive, send_wrapper
            )

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body:
                    raise _BodyTooLarge
            return message

        try:
            if method in _UNSAFE_METHODS and not self._same_site_ok(headers, scope):
                await reject(403, "Cross-site request blocked.")
                return
            declared = headers.get("content-length")
            if declared is not None:
                try:
                    too_big = int(declared) > self.max_body
                except ValueError:
                    await reject(400, "Invalid Content-Length.")
                    return
                if too_big:
                    await reject(413, "Request body too large.")
                    return
            await self.app(scope, limited_receive, send_wrapper)
        except _BodyTooLarge:
            if state["started"]:
                raise
            await reject(413, "Request body too large.")
        finally:
            logger.info(
                "%s %s -> %s %.0fms id=%s",
                method,
                path,
                state["status"],
                (time.perf_counter() - started) * 1000,
                request_id,
            )


def install(app: Any, cors_origins: Optional[List[str]] = None) -> None:
    """Add the middleware to a FastAPI / Starlette app. Call after the CORS middleware."""
    app.add_middleware(SecurityMiddleware, allowed_origins=list(cors_origins or []))
