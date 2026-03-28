from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    SECRET_KEY: str = "your-super-secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    DATABASE_URL: str = "sqlite+aiosqlite:///./test.db" # Changed to SQLite for easier local setup, switch to Postgres later if needed
    SMTP_SERVER: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = "your-email@gmail.com"
    SMTP_PASSWORD: str = "your-app-password"
    CFO_EMAIL: str = "cfo@company.com"
    CEO_EMAIL: str = "ceo@company.com"

    class Config:
        env_file = ".env"
        extra = "allow"

settings = Settings()
