from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI


def register_jobs(scheduler: AsyncIOScheduler, app: FastAPI) -> None:
    """Add the application's jobs here with `scheduler.add_job`; this runs at every startup."""
