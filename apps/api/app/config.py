from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings. Read from the environment; never from committed files."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://rootline:rootline-local-dev@localhost:5440/rootline"
    cors_origins: str = "http://localhost:3000"
    # Host names the API answers to. "api" is its name inside Compose, "testserver" the test client's.
    allowed_hosts: str = "localhost,127.0.0.1,api,testserver"
    db_connect_timeout_s: int = 3
    # off: the rule-based investigator only. live: call Gemini. replay: serve recorded answers only.
    llm_mode: str = "off"
    llm_cache_dir: str = "recordings"
    gemini_api_key: str = ""
    gemini_project: str = "default"


def get_settings() -> Settings:
    return Settings()
