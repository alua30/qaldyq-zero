import os


class Settings:
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+asyncpg://qaldyq:qaldyq@localhost:5432/qaldyq")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    TOKEN_HOURS = 24 * 7
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
    SMTP_HOST = os.getenv("SMTP_HOST", "")
    SMTP_PORT = int(os.getenv("SMTP_PORT", "587") or 587)
    SMTP_USER = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM = os.getenv("SMTP_FROM", "noreply@qaldyq.local")
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
    MAX_UPLOAD_BYTES = 8 * 1024 * 1024
    NOTIFY_RADIUS_KM = 10.0


settings = Settings()
