from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

try:
    from dotenv import load_dotenv

    _here = Path(__file__).resolve().parent.parent  # backend/

    for _file in (
        _here / ".env",
        _here / ".env.local",
        _here / ".env.development.local",
        _here.parent / ".env.development.local",
    ):
        load_dotenv(_file, override=False)
except ImportError:
    pass


def _origins() -> List[str]:
    raw = os.environ.get(
        "CORS_ORIGINS",
        "https://todo-list-mu-three-94.vercel.app/,http://127.0.0.1:5173",
    )
    return [o.strip() for o in raw.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "Premium Todo API"
    version: str = "1.0.0"
    cors_origins: List[str] = field(default_factory=_origins)


settings = Settings()
