from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    database_url: SecretStr
    jwt_signing_secret: SecretStr = Field(min_length=32)
    jwt_issuer: str = "aerosense-api"
    jwt_audience: str = "aerosense-web"
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    cors_origins: str = "http://localhost:3000"
    display_timezone: str = "Asia/Kolkata"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    db_pool_size: int = Field(default=5, ge=1, le=50)
    enable_ml_routes: bool = True
    serverless_on_demand: bool = False
    db_connect_timeout: int = Field(default=3, ge=1, le=30)
    max_request_bytes: int = Field(default=65536, ge=4096, le=1048576)
    auth_concurrency: int = Field(default=4, ge=1, le=16)
    provider_timeout_seconds: float = Field(default=15, ge=1, le=60)
    provider_max_attempts: int = Field(default=3, ge=1, le=5)
    provider_max_backoff_seconds: float = Field(default=10, ge=0, le=30)
    provider_cache_seconds: int = Field(default=900, ge=1, le=86400)
    provider_user_agent: str = "AeroSenseAI/0.3 (academic environmental research)"
    openaq_api_key: SecretStr = SecretStr("")
    cpcb_api_key: SecretStr = SecretStr("")
    cpcb_dataset_path: str = ""
    cpcb_manifest_path: str = ""
    osm_tile_url: str = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    ml_dataset_root: Path = ROOT / "ml" / "datasets" / "processed"
    model_artifact_root: Path = ROOT / "ml" / "saved_models"
    ml_artifact_signing_secret: SecretStr | None = None
    ml_threads: int = Field(default=2, ge=1, le=8)

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except Exception:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL") from None
        if url.drivername != "postgresql+psycopg" or not url.database or not url.host:
            raise ValueError("Use postgresql+psycopg://user:password@host:port/database")
        return value

    @field_validator("display_timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except Exception:
            raise ValueError("Unknown IANA timezone") from None
        return value

    @property
    def allowed_origins(self) -> list[str]:
        return [s.strip().rstrip("/") for s in self.cors_origins.split(",") if s.strip()]

    @model_validator(mode="after")
    def secure_settings(self):
        for origin in self.allowed_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username
                or "*" in origin
            ):
                raise ValueError("CORS origins must be explicit HTTP(S) origins")
            if self.app_env == "production" and parsed.scheme != "https":
                raise ValueError("Production CORS origins require HTTPS")
        if self.app_env == "production":
            url = make_url(self.database_url.get_secret_value())
            if url.query.get("sslmode") not in {"verify-full", "verify-ca"}:
                raise ValueError("Production PostgreSQL requires verified TLS")
        if len(set(self.jwt_signing_secret.get_secret_value())) < 12:
            raise ValueError("JWT signing secret must be randomly generated")
        return self
