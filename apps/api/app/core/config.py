from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "MedVantage ZA — Medical Practice ERP & Intelligence"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"
    DATABASE_URL: str = "sqlite+aiosqlite:///./medvantage_za.db"
    JWT_SECRET: str = "medvantage-za-dev-secret-change-in-prod-popia-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    DEFAULT_TIMEZONE: str = "Africa/Johannesburg"
    SA_VAT_RATE: float = 0.15
    SA_CLAIM_DEADLINE_DAYS: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()
