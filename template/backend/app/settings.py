from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=False)

    database_path: Path = Path("data/app.db")
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"
    shutdown_drain_timeout: int = 10
    shutdown_cleanup_timeout: int = 15
    forwarded_allow_ips: str = Field(
        "127.0.0.0/8,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7",
        validation_alias="FORWARDED_ALLOW_IPS",
    )


@lru_cache
def get_settings() -> Settings:
    # Loads backend/.env into the environment without overriding variables already set.
    load_dotenv(ENV_FILE)
    return Settings()
