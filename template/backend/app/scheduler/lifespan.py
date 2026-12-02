import asyncio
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
        in_flight = await scheduler.wait_for_runs(app.state.work_deadline)
        scheduler.shutdown(wait=False)
        # AsyncIOScheduler.shutdown only queues the real shutdown on the event loop.
        await asyncio.sleep(0)
        if in_flight:
            logger.warning("scheduler stopped", in_flight=in_flight)
        else:
            logger.info("scheduler stopped")
