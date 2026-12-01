from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


def _origins() -> List[str]:
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "Premium Todo API"
    version: str = "1.0.0"
    cors_origins: List[str] = field(default_factory=_origins)


settings = Settings()
