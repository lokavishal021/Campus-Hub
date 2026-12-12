"""Application configuration loaded from environment variables or .env."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


def _load_dotenv_into_env(env_path: Path) -> None:
    """Load simple KEY=VALUE lines from a .env file if it exists."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _parse_cors_origins(raw_value: str | None) -> List[str]:
    """Parse comma-separated CORS origins with React dev defaults."""
    if not raw_value:
        return ["http://localhost:3000", "http://localhost:5173"]
    return [origin.strip() for origin in raw_value.split(",") if origin.strip()]


_load_dotenv_into_env(Path(__file__).resolve().parents[2] / ".env")


@dataclass(frozen=True)
class Settings:
    """Settings for the Smart Campus Hub FastAPI backend."""

    APP_NAME: str = os.getenv("APP_NAME", "Smart Campus Hub API")
    APP_VERSION: str = os.getenv("APP_VERSION", "0.1.0")
    API_PREFIX: str = os.getenv("API_PREFIX", "/api/v1")
    CORS_ORIGINS: List[str] = field(
        default_factory=lambda: _parse_cors_origins(os.getenv("CORS_ORIGINS"))
    )


settings = Settings()
