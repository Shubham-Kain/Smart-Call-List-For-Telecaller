import os
from functools import lru_cache
from zoneinfo import ZoneInfo
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application configuration loaded from environment variables."""

    def __init__(self) -> None:
        self.APP_PIN: str = os.getenv("APP_PIN", "1234")
        self.SESSION_SECRET: str = os.getenv(
            "SESSION_SECRET", "finequs-dev-secret-change-in-production"
        )
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash"
        self.DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./finequs.db") or "sqlite:///./finequs.db"
        self.AI_MODE: str = (os.getenv("AI_MODE", "gemini") or "gemini").lower()
        self.APP_ENV: str = (os.getenv("APP_ENV", "development") or "development").lower()
        self.TIMEZONE_NAME: str = "Asia/Kolkata"
        self.TZ: ZoneInfo = ZoneInfo(self.TIMEZONE_NAME)
        self.SESSION_COOKIE_NAME: str = "finequs_session"
        self.CSRF_COOKIE_NAME: str = "finequs_csrf"
        self.SESSION_MAX_AGE: int = 60 * 60 * 24 * 7  # 7 days

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
