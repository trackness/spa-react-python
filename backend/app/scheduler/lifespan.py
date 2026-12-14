import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

import structlog
from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
    JobExecutionEvent,
    JobSubmissionEvent,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI

from app.scheduler import jobs

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def scheduler_lifespan(app: FastAPI) -> AsyncGenerator[None]:
    runs = 0

    def count_runs(event: JobSubmissionEvent | JobExecutionEvent) -> None:
        nonlocal runs
        if isinstance(event, JobSubmissionEvent):
            runs += len(event.scheduled_run_times)
        else:
            runs -= 1

    async def wait_for_runs(timeout: float) -> None:
        with suppress(TimeoutError):
            async with asyncio.timeout(timeout):
                while runs:
                    await asyncio.sleep(0.05)

    scheduler = AsyncIOScheduler(
        timezone="UTC", job_defaults={"misfire_grace_time": 60}
    )
    scheduler.add_listener(
        count_runs,
        EVENT_JOB_SUBMITTED | EVENT_JOB_EXECUTED | EVENT_JOB_ERROR | EVENT_JOB_MISSED,
    )
    jobs.register_jobs(scheduler, app)
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("scheduler started")
    try:
        yield
    finally:
        # AsyncIOScheduler.shutdown() cancels the runs in progress, even with wait=True.
        scheduler.pause()
        await wait_for_runs(app.state.settings.shutdown_cleanup_timeout)
        scheduler.shutdown()
        # Time for cancelled runs to clean up and log, while the client is still open.
        await wait_for_runs(1)
