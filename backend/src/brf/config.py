from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings, read from environment variables with the same names."""

    # min_length=1 also rejects an empty value like "DATABASE_URL="
    database_url: str = Field(min_length=1)


def get_settings() -> Settings:
    return Settings()
