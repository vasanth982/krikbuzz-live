from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"
    database_url: str = "sqlite:///./krikbuzz.db"

    jwt_secret: str = "dev-only-insecure-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    simulator_enabled: bool = True
    simulator_interval_seconds: float = 3.0
    demo_match_id: str = "demo"
    demo_overs_limit: int = 20

    admin_email: str = ""
    admin_password: str = ""
    admin_name: str = "Match Admin"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    redis_url: str = ""

    chat_max_messages: int = 5
    chat_window_seconds: int = 10
    chat_max_length: int = 500

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def is_redis_configured(self) -> bool:
        return bool(self.redis_url and self.redis_url.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()

