from fastapi import FastAPI

from app.scheduler.registration import Scheduler


def register_jobs(scheduler: Scheduler, app: FastAPI) -> None:
    """Declare the application's code-defined schedules here, each with `add_job`; they are recreated at every startup."""
