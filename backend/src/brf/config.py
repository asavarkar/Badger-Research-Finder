from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """App settings, read from environment variables with the same names."""

    database_url: str


def get_settings() -> Settings:
    return Settings()
