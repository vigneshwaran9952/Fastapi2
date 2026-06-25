"""
Fanam Guard - FastAPI Configuration
Replaces Django settings.py
"""

import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import List


# ==========================================================
# BASE DIRECTORY
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent.parent


# ==========================================================
# SETTINGS CLASS
# ==========================================================

class Settings(BaseSettings):

    # ------------------------------------------------------
    # APP INFO
    # ------------------------------------------------------

    APP_NAME: str = "Fanam Guard"
    VERSION: str = "1.0.0"
    DEBUG: bool = True

    # ------------------------------------------------------
    # SECURITY
    # ------------------------------------------------------

    SECRET_KEY: str = "super-secret-key-change-in-production"

    # ------------------------------------------------------
    # DATABASE (PostgreSQL)
    # ------------------------------------------------------

    DB_NAME: str
    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str = "localhost"
    DB_PORT: str = "5432"

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql+psycopg2://{self.DB_USER}:"
            f"{self.DB_PASSWORD}@{self.DB_HOST}:"
            f"{self.DB_PORT}/{self.DB_NAME}"
        )

    # ------------------------------------------------------
    # EMAIL (SMTP)
    # ------------------------------------------------------

    EMAIL_HOST: str = "smtp.gmail.com"
    EMAIL_PORT: int = 587
    EMAIL_USE_TLS: bool = True

    YAGMAIL_USER: str | None = None
    YAGMAIL_PASS: str | None = None

    # ------------------------------------------------------
    # API KEYS
    # ------------------------------------------------------

    GOOGLE_API_KEY: str | None = None
    SERPAPI_KEY: str | None = None

    # ------------------------------------------------------
    # RATE LIMIT / USAGE
    # ------------------------------------------------------

    MAX_QUESTIONS: int = 15
    COOLDOWN_SECONDS: int = 12 * 60 * 60

    # ------------------------------------------------------
    # BUSINESS CONFIG
    # ------------------------------------------------------

    COUNTRIES: List[str] = ["India", "US", "UAE", "China"]

    SECTORS: List[str] = [
        "Banking",
        "Finance",
        "Environment",
        "Healthcare",
        "Shariat",
        "Ancillary Service Providers",
        "Banking and Fintech",
        "Cryptocurrency and Blockchain related Services",
        "Financial Advisory Services",
        "Fund Management & Custodian",
        "Insurtech",
        "Investment and wealth management platforms",
        "Lending platforms",
        "Payment service providers",
        "Regtech"
    ]

    # ------------------------------------------------------
    # MEDIA & FILE STORAGE
    # ------------------------------------------------------

    MEDIA_ROOT: Path = BASE_DIR / "data"
    MEDIA_URL: str = "/data/"

    TTS_AUDIO_DIR: Path = MEDIA_ROOT / "tts_audio"

    # ------------------------------------------------------
    # CORS
    # ------------------------------------------------------

    CORS_ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000"
    ]

    class Config:
        env_file = ".env"
        extra = "allow"


# ==========================================================
# INITIALIZE SETTINGS
# ==========================================================

settings = Settings()


# ==========================================================
# ENSURE DIRECTORIES EXIST
# ==========================================================

os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
os.makedirs(settings.TTS_AUDIO_DIR, exist_ok=True)