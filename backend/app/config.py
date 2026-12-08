"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="The Lost & Found Detective")
    app_env: str = Field(default="development")
    debug: bool = Field(default=False)
    frontend_url: str = Field(default="http://localhost:5173")
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")
    rate_limit_default: str = Field(default="60/minute")
    max_image_size_mb: int = Field(default=5, ge=1, le=20)

    # MongoDB Atlas
    mongodb_uri: str = Field(default="")
    mongodb_db_name: str = Field(default="lost_found_detective")

    # JWT Authentication
    jwt_secret_key: str = Field(default="change-me-in-production-use-32-plus-chars")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=1440, ge=5)

    # Cloudinary
    cloudinary_cloud_name: str = Field(default="")
    cloudinary_api_key: str = Field(default="")
    cloudinary_api_secret: str = Field(default="")

    # Google Gemini API (used in Phase 4+)
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash-lite")

    # SMTP Email Notifications (used in Phase 7+)
    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from_email: str = Field(default="")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def max_image_bytes(self) -> int:
        return self.max_image_size_mb * 1024 * 1024

    @property
    def is_mongodb_configured(self) -> bool:
        return bool(
            self.mongodb_uri
            and "<username>" not in self.mongodb_uri
            and "<password>" not in self.mongodb_uri
            and "<cluster>" not in self.mongodb_uri
        )

    @property
    def is_cloudinary_configured(self) -> bool:
        return bool(
            self.cloudinary_cloud_name
            and self.cloudinary_api_key
            and self.cloudinary_api_secret
            and self.cloudinary_cloud_name != "your_cloud_name"
        )

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key != "your_gemini_api_key")


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()

