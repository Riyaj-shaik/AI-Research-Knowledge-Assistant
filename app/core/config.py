"""
config.py - Centralised application configuration loaded from environment variables.
"""

import os
import secrets
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # ── Gemini ────────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str        = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str          = os.getenv("GEMINI_MODEL", "models/gemini-3.5-flash-lite")
    EMBEDDING_MODEL: str       = os.getenv("EMBEDDING_MODEL", "models/gemini-embedding-001")

    # ── Storage ───────────────────────────────────────────────────────────────
    DATABASE_URL: str          = os.getenv("DATABASE_URL") or "sqlite:///data/app.db"
    MODEL_DIR: str             = os.getenv("MODEL_DIR", "data/models")

    # ── Accounts ──────────────────────────────────────────────────────────────
    # Signs login cookies. Without a fixed value, a restart logs everyone out.
    SECRET_KEY: str            = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    COOKIE_SECURE: bool        = os.getenv("COOKIE_SECURE", "false").lower() == "true"  # true on HTTPS
    MAX_DOCUMENTS_PER_USER: int = int(os.getenv("MAX_DOCUMENTS_PER_USER", 20))
    MAX_QUESTIONS_PER_DAY: int = int(os.getenv("MAX_QUESTIONS_PER_DAY", 100))

    # ── Processing ────────────────────────────────────────────────────────────
    CHUNK_SIZE: int            = int(os.getenv("CHUNK_SIZE", 800))
    CHUNK_OVERLAP: int         = int(os.getenv("CHUNK_OVERLAP", 100))
    TOP_K_RESULTS: int         = int(os.getenv("TOP_K_RESULTS", 10))
    MAX_FILE_SIZE_MB: int      = int(os.getenv("MAX_FILE_SIZE_MB", 50))

    # ── ML Classification ─────────────────────────────────────────────────────
    CATEGORIES: list           = [
        "Artificial Intelligence",
        "Machine Learning",
        "Computer Vision",
        "Natural Language Processing",
        "Robotics",
        "Cyber Security",
        "Cloud Computing",
    ]
    MAX_VOCAB_SIZE: int        = 10000
    MAX_SEQUENCE_LENGTH: int   = 500
    ML_MODEL_FILE: str         = "data/models/classifier.pt"
    TOKENIZER_FILE: str        = "data/models/tokenizer.json"

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str             = os.getenv("LOG_LEVEL", "INFO")


settings = Settings()
