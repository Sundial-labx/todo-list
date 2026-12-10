from __future__ import annotations

import os
import threading
import time
from collections import deque
from typing import Deque, Dict

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import registry
from .accounts import User
from .deps import clear_session_cookie, current_user, session_token, set_session_cookie
from .errors import RateLimitError

__all__ = ["router", "reset_rate_limits"]


def _no_store(response: Response) -> None:
    """Auth responses carry personal data and cookies: never let a cache keep them."""
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/auth", tags=["auth"], dependencies=[Depends(_no_store)])


# ---------------------------------------------------------------------------
# Request / response models. Length caps only bound the payload; the real rules (and their
# friendly messages) live in security.validate_username / validate_password.
# ---------------------------------------------------------------------------
class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(_Body):
    username: str = Field(max_length=256)
    password: str = Field(max_length=1024)


class PasswordChange(_Body):
    current_password: str = Field(max_length=1024)
    new_password: str = Field(max_length=1024)


class PasswordConfirm(_Body):
    password: str = Field(max_length=1024)


class UserOut(BaseModel):
    id: int
    username: str
    created: str


# ---------------------------------------------------------------------------
# Rate limiting (sliding window, in memory, bounded, thread-safe)
# ---------------------------------------------------------------------------
def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


class _Limiter:
    def __init__(self, limit: int, window: float, max_keys: int = 20_000) -> None:
        self.limit, self.window, self.max_keys = limit, window, max_keys
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> int:
        """Record an attempt. Returns 0 if allowed, else the seconds until it would be."""
        now = time.monotonic()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return max(1, int(self.window - (now - q[0])) + 1)
            q.append(now)
            if len(self._hits) > self.max_keys:
                self._prune(now)
            return 0

    def _prune(self, now: float) -> None:
        for k in [
            k for k, q in self._hits.items() if not q or now - q[-1] > self.window
        ]:
            del self._hits[k]
        while len(self._hits) > self.max_keys:  # still too many: drop the oldest keys
            del self._hits[next(iter(self._hits))]

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


_login_limiter = _Limiter(_env_int("AUTH_LOGIN_LIMIT", 30), 10 * 60)  # per IP
_register_limiter = _Limiter(_env_int("AUTH_REGISTER_LIMIT", 10), 60 * 60)  # per IP
_sensitive_limiter = _Limiter(
    _env_int("AUTH_SENSITIVE_LIMIT", 5), 10 * 60
)  # per signed-in user


def reset_rate_limits() -> None:
    """For tests."""
    for limiter in (_login_limiter, _register_limiter, _sensitive_limiter):
        limiter.clear()


def _client_ip(request: Request) -> str:
    """The caller's address. X-Forwarded-For is only believed when TRUST_PROXY is set, i.e. when a
    proxy you control (Vercel, nginx) always overwrites it; otherwise anyone could spoof it.
    """
    if os.environ.get("TRUST_PROXY", "").strip().lower() in {"1", "true", "yes"}:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded[:64]
    return request.client.host if request.client else "unknown"


def _throttle(limiter: _Limiter, key: str) -> None:
    wait = limiter.hit(key)
    if wait:
        raise RateLimitError("Too many attempts. Try again later.", retry_after=wait)


def _empty(request: Request, *, clear_cookie: bool = False) -> Response:
    response = Response(status_code=204)
    response.headers["Cache-Control"] = "no-store"
    if clear_cookie:
        clear_session_cookie(request, response)
    return response


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------
@router.post("/register", response_model=UserOut, status_code=201)
def register(body: Credentials, request: Request, response: Response) -> dict:
    """Create an account and sign it in."""
    _throttle(_register_limiter, _client_ip(request))
    accounts = registry.accounts()
    accounts.register(body.username, body.password)
    user, token = accounts.login(body.username, body.password)
    set_session_cookie(request, response, token)
    return user.to_dict()


@router.post("/login", response_model=UserOut)
def login(body: Credentials, request: Request, response: Response) -> dict:
    _throttle(_login_limiter, _client_ip(request))
    accounts = registry.accounts()
    previous = session_token(request)
    user, token = accounts.login(body.username, body.password)
    if (
        previous
    ):  # signing in again replaces the old session instead of leaving it alive
        accounts.logout(previous)
    set_session_cookie(request, response, token)
    return user.to_dict()


@router.post("/logout", status_code=204, response_class=Response)
def logout(request: Request) -> Response:
    """Always succeeds from the browser's point of view: the cookie is cleared either way."""
    token = session_token(request)
    if token:
        registry.accounts().logout(token)
    return _empty(request, clear_cookie=True)


# ---------------------------------------------------------------------------
# Signed in
# ---------------------------------------------------------------------------
@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> dict:
    return user.to_dict()


@router.post("/password", status_code=204, response_class=Response)
def change_password(
    body: PasswordChange, request: Request, user: User = Depends(current_user)
) -> Response:
    """Change the password and sign out every other device; this browser stays signed in."""
    _throttle(_sensitive_limiter, f"pw:{user.id}")
    registry.accounts().change_password(
        user.id,
        body.current_password,
        body.new_password,
        keep_token=session_token(request),
    )
    return _empty(request)


@router.post("/logout-all", status_code=204, response_class=Response)
def logout_all(request: Request, user: User = Depends(current_user)) -> Response:
    registry.accounts().logout_everywhere(user.id)
    return _empty(request, clear_cookie=True)


@router.post("/delete-account", status_code=204, response_class=Response)
def delete_account(
    body: PasswordConfirm, request: Request, user: User = Depends(current_user)
) -> Response:
    """Permanently delete the account and everything in it. Needs the password again."""
    _throttle(_sensitive_limiter, f"del:{user.id}")
    registry.accounts().delete_account(user.id, body.password)
    return _empty(request, clear_cookie=True)
