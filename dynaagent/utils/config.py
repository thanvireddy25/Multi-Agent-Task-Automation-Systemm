import os
import secrets
import logging
from typing import Optional, List
from dotenv import load_dotenv

load_dotenv()

_EPHEMERAL_JWT_SECRET = secrets.token_urlsafe(48)

def _resolve_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET_KEY") or os.getenv("AUTH_SECRET_KEY") or ""
    if env_secret and env_secret != "replace_with_a_secure_random_secret_key":
        return env_secret
    return _EPHEMERAL_JWT_SECRET

def _resolve_cors_origins() -> List[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
    )
    return [o.strip() for o in raw.split(",") if o.strip()]

try:
    from pydantic_settings import BaseSettings
    class Settings(BaseSettings):
        OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY", "")
        REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        DYNAAGENT_DB_PATH: str = os.getenv("DYNAAGENT_DB_PATH", "dynaagent_memory.db")

        DEFAULT_MINI_MODEL: str = os.getenv("DEFAULT_MINI_MODEL", "gpt-5-mini")
        DEFAULT_REASONING_MODEL: str = os.getenv("DEFAULT_REASONING_MODEL", "gpt-5.4")

        DEFAULT_MAX_TOKENS: int = int(os.getenv("DEFAULT_MAX_TOKENS", "50000"))
        DEFAULT_MAX_COST: float = float(os.getenv("DEFAULT_MAX_COST", "1.00"))
        DEFAULT_MAX_STEPS: int = int(os.getenv("DEFAULT_MAX_STEPS", "10"))
        DEFAULT_MAX_TIME_SEC: float = float(os.getenv("DEFAULT_MAX_TIME_SEC", "180.0"))
        MAX_CONCURRENT_WORKERS: int = int(os.getenv("MAX_CONCURRENT_WORKERS", "5"))

        LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
        DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() in ("true", "1", "yes")
        AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini").lower()
        GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY", os.getenv("GEMINI_KEY", os.getenv("GOOGLE_API_KEY", "")))
        DEFAULT_GEMINI_MODEL: str = os.getenv("DEFAULT_GEMINI_MODEL", "gemini-2.5-flash")

        JWT_SECRET_KEY: str = _resolve_jwt_secret()
        JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
        JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
        COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in ("true", "1", "yes")
        CORS_ORIGINS: List[str] = _resolve_cors_origins()
except ImportError:
    class Settings:
        """
        Centralized Application Configuration for DYNAAGENT.
        Reads settings from environment variables or .env file.
        """
        def __init__(self):
            self.OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY", "")
            self.REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
            self.DYNAAGENT_DB_PATH: str = os.getenv("DYNAAGENT_DB_PATH", "dynaagent_memory.db")

            self.DEFAULT_MINI_MODEL: str = os.getenv("DEFAULT_MINI_MODEL", "gpt-5-mini")
            self.DEFAULT_REASONING_MODEL: str = os.getenv("DEFAULT_REASONING_MODEL", "gpt-5.4")

            self.DEFAULT_MAX_TOKENS: int = int(os.getenv("DEFAULT_MAX_TOKENS", "50000"))
            self.DEFAULT_MAX_COST: float = float(os.getenv("DEFAULT_MAX_COST", "1.00"))
            self.DEFAULT_MAX_STEPS: int = int(os.getenv("DEFAULT_MAX_STEPS", "10"))
            self.DEFAULT_MAX_TIME_SEC: float = float(os.getenv("DEFAULT_MAX_TIME_SEC", "180.0"))
            self.MAX_CONCURRENT_WORKERS: int = int(os.getenv("MAX_CONCURRENT_WORKERS", "5"))

            self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
            self.DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() in ("true", "1", "yes")
            self.AI_PROVIDER: str = os.getenv("AI_PROVIDER", "gemini").lower()
            self.GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY", os.getenv("GEMINI_KEY", os.getenv("GOOGLE_API_KEY", "")))
            self.DEFAULT_GEMINI_MODEL: str = os.getenv("DEFAULT_GEMINI_MODEL", "gemini-2.5-flash")

            self.JWT_SECRET_KEY: str = _resolve_jwt_secret()
            self.JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
            self.JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))
            self.COOKIE_SECURE: bool = os.getenv("COOKIE_SECURE", "false").lower() in ("true", "1", "yes")
            self.CORS_ORIGINS: List[str] = _resolve_cors_origins()

settings = Settings()

def setup_logging(level: Optional[str] = None):
    """
    Configures structured logging across all dynaagent modules.
    """
    lvl = level or settings.LOG_LEVEL
    log_format = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    numeric_level = getattr(logging, lvl.upper(), logging.INFO)
    logging.basicConfig(level=numeric_level, format=log_format, force=True)
