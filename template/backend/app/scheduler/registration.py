import asyncio
import contextlib
import functools
import inspect
import time
from collections.abc import Callable, Coroutine, Mapping
from typing import Any, Literal
from zoneinfo import ZoneInfo

from apscheduler.job import Job
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.base import BaseTrigger
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

TRIGGERS: dict[str, Callable[..., BaseTrigger]] = {
    "cron": CronTrigger,
    "date": DateTrigger,
    "interval": IntervalTrigger,
}


class Scheduler(AsyncIOScheduler):
    """APScheduler's AsyncIOScheduler, counting the job runs in flight so shutdown can wait for them."""

    def __init__(self, *, timezone: ZoneInfo) -> None:
        super().__init__(timezone=timezone)
        self.in_flight = 0
        self._idle = asyncio.Event()

    async def track(self, run: Coroutine[Any, Any, Any]) -> Any:
        self.in_flight += 1
        try:
            return await run
        finally:
            self.in_flight -= 1
            if not self.in_flight:
                self._idle.set()

    async def wait_for_runs(self, deadline: float) -> int:
        await asyncio.sleep(
            0
        )  # runs submitted before the pause take their first step, so they are counted
        while self.in_flight and (remaining := deadline - time.monotonic()) > 0:
            self._idle.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._idle.wait(), remaining)
        return self.in_flight


def add_job(
    scheduler: Scheduler,
    func: Callable[..., Any],
    trigger: Literal["cron", "date", "interval"],
    *,
    id: str,
    timezone: str,
    max_instances: int,
    misfire_grace_time: int | None,
    coalesce: bool,
    trigger_args: Mapping[str, Any],
    kwargs: Mapping[str, Any] | None = None,
) -> Job:
    inspect.signature(func).bind(
        **(kwargs or {})
    )  # the wrapper hides func's signature from APScheduler's own check
    call = (
        func
        if inspect.iscoroutinefunction(func)
        else functools.partial(asyncio.to_thread, func)
    )

    @functools.wraps(func)
    async def counted(**job_kwargs: Any) -> Any:
        return await scheduler.track(call(**job_kwargs))

    return scheduler.add_job(
        counted,
        TRIGGERS[trigger](**trigger_args, timezone=ZoneInfo(timezone)),
        kwargs=kwargs,
        id=id,
        max_instances=max_instances,
        misfire_grace_time=misfire_grace_time,
        coalesce=coalesce,
        replace_existing=True,
    )
