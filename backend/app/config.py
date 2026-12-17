from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://meetup:meetup@localhost:5433/meetups"
    test_database_url: str = "postgresql+psycopg://meetup:meetup@localhost:5433/meetups_test"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    cors_origins: str = ""
    public_url: str = "http://localhost:8000"
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    reminder_minutes: int = 60
    utc_offset_hours: int = 5

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
