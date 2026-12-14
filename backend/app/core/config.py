"""Application configuration loaded from environment variables or .env."""

from dataclasses import dataclass, field
import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_PATH = BACKEND_DIR / ".env"


def load_backend_env(env_path: Path | None = None, *, override: bool = False) -> Path:
    """Load environment variables from ``backend/.env`` if the file exists."""
    target_path = DEFAULT_ENV_PATH if env_path is None else Path(env_path)
    if target_path.is_file():
        load_dotenv(dotenv_path=target_path, override=override)
    return target_path


def _parse_cors_origins(raw_value: str | None) -> List[str]:
    """Parse comma-separated CORS origins with React/Vite dev and Render defaults."""
    if not raw_value:
        origins = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
        render_url = (os.getenv("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
        if render_url and render_url not in origins:
            origins.append(render_url)
        return origins
    return [origin.strip() for origin in raw_value.split(",") if origin.strip()]


load_backend_env()


@dataclass(frozen=True)
class Settings:
    """Settings for the Smart Campus Hub FastAPI backend."""

    APP_NAME: str = field(
        default_factory=lambda: os.getenv("APP_NAME", "Smart Campus Hub API")
    )
    APP_VERSION: str = field(
        default_factory=lambda: os.getenv("APP_VERSION", "0.1.0")
    )
    API_PREFIX: str = field(
        default_factory=lambda: os.getenv("API_PREFIX", "/api/v1")
    )
    CORS_ORIGINS: List[str] = field(
        default_factory=lambda: _parse_cors_origins(os.getenv("CORS_ORIGINS"))
    )
    MONGODB_URI: str = field(
        default_factory=lambda: os.getenv("MONGODB_URI", "mongodb://localhost:27017/")
    )
    MONGODB_DATABASE: str = field(
        default_factory=lambda: os.getenv("MONGODB_DATABASE", "resource_management")
    )
    UPLOAD_DIR: str = field(
        default_factory=lambda: os.getenv("UPLOAD_DIR", "uploads")
    )
    BASE_URL: str = field(
        default_factory=lambda: (
            os.getenv("BASE_URL")
            or os.getenv("RENDER_EXTERNAL_URL")
            or "http://localhost:8000"
        ).rstrip("/")
    )

    @property
    def upload_path(self) -> Path:
        """Return resolved filesystem path for uploaded files."""
        raw = Path(self.UPLOAD_DIR)
        return raw if raw.is_absolute() else BACKEND_DIR / raw

    def __repr__(self) -> str:
        """Redact MongoDB connection credentials in string representations."""
        return (
            "Settings("
            f"APP_NAME={self.APP_NAME!r}, "
            f"APP_VERSION={self.APP_VERSION!r}, "
            f"API_PREFIX={self.API_PREFIX!r}, "
            f"CORS_ORIGINS={self.CORS_ORIGINS!r}, "
            "MONGODB_URI='<redacted>', "
            f"MONGODB_DATABASE={self.MONGODB_DATABASE!r}, "
            f"UPLOAD_DIR={self.UPLOAD_DIR!r}, "
            f"BASE_URL={self.BASE_URL!r}"
            ")"
        )


settings = Settings()
