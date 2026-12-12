from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Read from the environment; never from committed files."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://rootline:rootline-local-dev@localhost:5440/rootline"
    cors_origins: str = "http://localhost:3000"
    db_connect_timeout_s: int = 3


def get_settings() -> Settings:
    return Settings()
