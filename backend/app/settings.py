import logging
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    # Ignored, an empty HOST would leave a container healthy but unreachable.
    model_config = SettingsConfigDict(env_ignore_empty=False)

    database_path: Path = Path("data/app.db")
    host: str = Field("127.0.0.1", min_length=1)
    port: int = Field(8000, ge=1, le=65535)
    log_level: str = "INFO"
    shutdown_drain_timeout: int = Field(10, ge=0)
    shutdown_cleanup_timeout: int = Field(15, ge=0)
    static_dir: Path | None = None
    forwarded_allow_ips: str = Field(
        "127.0.0.1,::1", validation_alias="FORWARDED_ALLOW_IPS"
    )

    @field_validator("database_path", "static_dir", mode="before")
    @classmethod
    def reject_empty_path(cls, value: object) -> object:
        # Path("") is Path("."), the working directory, not a database file or a build directory.
        if value == "":
            raise ValueError("must not be empty")
        return value

    @field_validator("log_level")
    @classmethod
    def known_log_level(cls, value: str) -> str:
        # configure_logging upper-cases the level before handing it to logging.
        if value.upper() not in logging.getLevelNamesMapping():
            raise ValueError(f"must be one of {sorted(logging.getLevelNamesMapping())}")
        return value


@lru_cache
def get_settings() -> Settings:
    # Loads backend/.env into the environment without overriding variables already set.
    load_dotenv(ENV_FILE)
    return Settings()
