from pydantic_settings import BaseSettings
from pydantic import AnyUrl

class Settings(BaseSettings):
    APP_NAME: str = "LMS SaaS Auth"
    ENV: str = "dev"
    SECRET_KEY: str = "change-this"
    ACCESS_TOKEN_EXPIRES_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRES_DAYS: int = 7
    JWT_ALG: str = "HS256"

    DATABASE_URL: str = "sqlite+aiosqlite:///./app.db"

    SMTP_HOST: str | None = None
    SMTP_PORT: int | None = None
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM: str | None = None

    CORS_ORIGINS: list[str] = ["http://localhost", "http://127.0.0.1"]

    # Cookies
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "strict"  # 'lax' | 'strict' | 'none'

    # OAuth provider credentials (optional)
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    FACEBOOK_CLIENT_ID: str | None = None
    FACEBOOK_CLIENT_SECRET: str | None = None
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    LINKEDIN_CLIENT_ID: str | None = None
    LINKEDIN_CLIENT_SECRET: str | None = None

    # Gemini (LLM parsing)
    GEMINI_API_KEY: str | None = "AIzaSyDSGARE9b_npbT0eY1xCVuX-I1K2ixPkTo"
    GEMINI_MODEL: str | None = "gemini-2.5-flash-lite"  # default model

    # OpenAI (legacy; unused if GEMINI_API_KEY is set)
    OPENAI_API_KEY: str | None = None
    OPENAI_BASE_URL: str | None = None  # optional, for Azure/alternate endpoints
    OPENAI_MODEL: str | None = None  # e.g., 'gpt-4.1-nano' or 'gpt-4o-mini'

    class Config:
        env_file = ".env"

settings = Settings()
