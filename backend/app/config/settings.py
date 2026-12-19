from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AIPG Platform"
    app_env: str = "development"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    supabase_url: str = "https://ujzidbzlxidtaadulfec.supabase.co"
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    fraud_agent_url: str = "http://127.0.0.1:8101"
    risk_agent_url: str = "http://127.0.0.1:8102"
    account_agent_url: str = "http://127.0.0.1:8103"
    compliance_agent_url: str = "http://127.0.0.1:8104"

    a2a_shared_secret: str = "aipg-local-dev-hmac-secret-change-in-prod"
    a2a_timeout_seconds: float = 15.0
    a2a_max_retries: int = 2

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_service_role(self) -> bool:
        return bool(self.supabase_service_role_key.strip())

    @property
    def llm_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())


@lru_cache()
def get_settings() -> Settings:
    return Settings()
