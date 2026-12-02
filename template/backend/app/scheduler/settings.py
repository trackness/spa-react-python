from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class SchedulerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCHEDULER_")

    timezone: ZoneInfo = ZoneInfo("UTC")
