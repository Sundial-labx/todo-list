from __future__ import annotations

import os
from typing import Optional

from fastapi import Request, Response

from . import registry
from . import security as sec
from .accounts import User
from .errors import NotAuthenticatedError

__all__ = [
    "clear_session_cookie",
    "current_user",
    "optional_user",
    "session_token",
    "set_session_cookie",
]


def _cookie_secure(request: Request) -> bool:
    """Whether the cookie gets the ``Secure`` flag (browser sends it over HTTPS only).

    ``COOKIE_SECURE=1|0`` forces it. Otherwise it is on when the request arrived over HTTPS (also
    behind a proxy that sets X-Forwarded-Proto) and always on on Vercel. A client can only fake
    this header to change the flag on its own cookie, which gains it nothing.
    """
    forced = os.environ.get("COOKIE_SECURE", "").strip().lower()
    if forced in {"1", "true", "yes"}:
        return True
    if forced in {"0", "false", "no"}:
        return False
    if os.environ.get("VERCEL"):
        return True
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return (proto or request.url.scheme) == "https"


def session_token(request: Request) -> Optional[str]:
    """The session token from the cookie, or None if absent or not shaped like one."""
    raw = request.cookies.get(sec.COOKIE_NAME)
    return raw if sec.looks_like_token(raw) else None


def set_session_cookie(request: Request, response: Response, token: str) -> None:
    response.set_cookie(value=token, **sec.cookie_settings(_cookie_secure(request)))


def clear_session_cookie(request: Request, response: Response) -> None:
    """Tell the browser to drop the cookie. Attributes must match those used to set it."""
    response.delete_cookie(
        key=sec.COOKIE_NAME,
        path="/",
        secure=_cookie_secure(request),
        httponly=True,
        samesite="lax",
    )


def current_user(request: Request) -> User:
    """The signed-in user, or ``NotAuthenticatedError`` (401; main.py clears the cookie).

    A plain ``def`` on purpose: FastAPI runs it in a worker thread, so the blocking database call
    does not stall the event loop. FastAPI caches it per request, so putting it on the router AND in
    a route's parameters still performs a single lookup.
    """
    token = session_token(request)
    if token is None:
        raise NotAuthenticatedError("Please sign in.")
    user = registry.accounts().get_user_for_token(token)
    request.state.user = user
    request.state.session_token = token
    return user


def optional_user(request: Request) -> Optional[User]:
    """Like ``current_user`` but returns None for anonymous visitors instead of raising."""
    try:
        return current_user(request)
    except NotAuthenticatedError:
        return None
