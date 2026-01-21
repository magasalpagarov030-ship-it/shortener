import secrets
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Shorty TG"
    secret_key: str = secrets.token_urlsafe(32)
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days
    bot_token: str = "8223028525:AAH4vKgBbGFz7fh9fyWpoFR4Kx17qI8GQPw"
    bot_username: str = "SuperPuperMagaSalppBot"
    database_url: str = "sqlite+aiosqlite:///./data.db"
    short_domain: str = "http://localhost:8000"
    poll_idle_seconds: int = 2
    login_ttl_seconds: int = 600  # 10 min

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

