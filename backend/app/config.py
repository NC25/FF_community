"""App settings, read from environment variables or backend/.env (see .env.example)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ffcommunity:ffcommunity@localhost:5432/ffcommunity"
    cors_origins: str = "http://localhost:5173"  # comma-separated
    # "dev": pick any user with the X-Dev-User header (fake login while building). Replaced by
    # Cognito in Phase 7; never use "dev" on a real server.
    auth_mode: str = "dev"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
