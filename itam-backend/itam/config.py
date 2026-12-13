from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ITAM_", extra="ignore")

    environment: Literal["test", "demo", "production"] = "production"
    database_url: str = "postgresql+psycopg://itam:itam@localhost:5432/itam"
    bot_token: SecretStr = SecretStr("")
    session_ttl_seconds: int = Field(default=86400, ge=300, le=604800)
    init_data_ttl_seconds: int = Field(default=300, ge=30, le=3600)
    admin_telegram_ids: set[int] = set()
    cors_origins: list[str] = []
    auth_requests_per_minute: int = Field(default=20, ge=1, le=100)
    checkin_requests_per_minute: int = Field(default=30, ge=1, le=100)

    @model_validator(mode="after")
    def validate_production(self):
        if self.environment == "production" and not self.bot_token.get_secret_value():
            raise ValueError("ITAM_BOT_TOKEN must be configured in production")
        if "*" in self.cors_origins:
            raise ValueError("CORS requires explicit frontend origins")
        if not self.database_url.startswith("postgresql+psycopg://"):
            raise ValueError("Only PostgreSQL via psycopg is supported")
        return self


settings = Settings()
