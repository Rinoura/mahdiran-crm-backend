from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Mahdiran E-Commerce CRM API"
    app_env: str = "development"
    database_url: str = "sqlite:///./mahdiran_crm.db"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: str = "dev-only-secret-key-replace-me"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    default_sla_hours: float = 8.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
