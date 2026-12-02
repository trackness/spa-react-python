import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI

from app.scheduler import jobs

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def scheduler_lifespan(app: FastAPI) -> AsyncGenerator[None]:
    scheduler = AsyncIOScheduler(timezone=app.state.scheduler_settings.timezone)
    jobs.register_jobs(scheduler, app)
    scheduler.start()
    app.state.scheduler = scheduler
    logger.info("scheduler started", jobs=[job.id for job in scheduler.get_jobs()])
    try:
        yield
    finally:
        scheduler.pause()
        scheduler.shutdown(wait=False)
        # AsyncIOScheduler.shutdown only queues the real shutdown on the event loop.
        await asyncio.sleep(0)
        logger.info("scheduler stopped")
