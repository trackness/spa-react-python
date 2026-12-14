import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.scheduler import jobs
from app.scheduler.registration import Scheduler

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def scheduler_lifespan(app: FastAPI) -> AsyncGenerator[None]:
    scheduler = Scheduler(timezone=app.state.scheduler_settings.timezone)
    jobs.register_jobs(scheduler, app)
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("scheduler started", jobs=[job.id for job in scheduler.get_jobs()])
    try:
        yield
    finally:
        scheduler.pause()
        in_flight = await scheduler.wait_for_runs(app.state.shutdown_deadline)
        scheduler.shutdown(wait=False)
        # shutdown only queues the real shutdown, which cancels the runs still in flight; waiting, at most 1 s, lets them unwind so their errors are logged before this returns.
        await scheduler.wait_for_runs(time.monotonic() + 1)
        if in_flight:
            logger.warning("scheduler stopped", in_flight=in_flight)
        else:
            logger.info("scheduler stopped")
