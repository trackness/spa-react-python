from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI


def register_jobs(scheduler: AsyncIOScheduler, app: FastAPI) -> None:
    """Declare the application's code-defined schedules here, each with `add_job`; they are recreated at every startup."""
