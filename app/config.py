from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg:///daily_ai_brief"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2:latest"
    instagram_access_token: str | None = None
    instagram_user_id: str | None = None
    instagram_asset_base_url: str | None = None
    instagram_graph_api_base_url: str = "https://graph.instagram.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()
