# SP6 — Scheduled jobs: design

- **Umbrella:** [`2026-11-26-spa-react-python-design.md`](2026-11-26-spa-react-python-design.md) (D0-xx). **Date:** 2026-11-26. **Status:** approved by the user, 2026-11-27.
- **Owns (§8):** BE-56, BE-57, BE-58, BE-59.
- **Depends on:**
  - SP2: the lifespan composition point, `owned_session()`, structured logging, and the cleanup deadline (D0-10).
  - SP3: `check:dev`, which gains a scheduler assertion.
  - SP4: the single-process container.
  - SP5: the OTLP export of job logs.
- **Delivers:** the in-process `AsyncIOScheduler`, the explicit-policy job registration helper, and graceful shutdown of in-flight jobs within the budget, as the cohesive `scheduler` feature (D6-05).

## 1. Intent

A project that needs periodic work registers a job in one place, with its timezone, overlap and missed-run policy spelled out. The job runs inside the application process, stops cleanly with it, and reports failures in the same logs as everything else. Nothing pretends to be durable: an interrupted run is simply lost.

## 2. Goals, non-goals, anti-goals

- **Goals:** BE-56–BE-59, as one cohesive feature that joins the core only at D0-06's integration points.
- **Non-goals (settled by the requirements):**
  - persistent or dynamically created schedules (BE-58);
  - durable queues or recovery of interrupted work (BE-57);
  - a demonstration job or a production test hook (BE-59).
- **Anti-goals:**
  - a second scheduler process;
  - a job with an implicit timezone or policy;
  - shutdown that cancels a running coroutine job or abandons a thread job's result while time remains in the budget.

## 3. Constraints

The units in §8, plus IN-01, IC-01–IC-07, CI-14, and APScheduler's current stable 3.x line. 4.x exists only as pre-releases (E6-01).

## 4. Approaches

| Decision | Options | Picked (my call) and why |
|---|---|---|
| Graceful stop of in-flight jobs | (a) `pause()`, then wait for in-flight runs (counted by the registration helper) up to the cleanup deadline, then `shutdown(wait=False)`. (b) `shutdown(wait=True)`. | **(a).** `AsyncIOExecutor.shutdown` ignores `wait` and cancels pending futures, interrupting coroutine jobs and discarding thread jobs' results, despite the general user-guide wording (E6-02). `pause()` stops new processing without stopping running jobs (E6-03). The in-flight count comes from wrapping job functions, not from private executor state. |
| How jobs run | (a) Plain `def` job functions, which run in the loop's default thread pool through the registration helper's coroutine wrapper (D6-02). (b) Coroutine jobs offloading database work themselves. | **(a), with (b) allowed.** The wrapper runs a plain function with `asyncio.to_thread`, which uses the event loop's default thread pool, the one the default `AsyncIOExecutor` would use for a non-coroutine function (E6-04, E6-11). That keeps synchronous SQLAlchemy work off the loop (BE-21) with no extra code in the job. |

## 5. Design

**D6-01 Module (`backend/app/scheduler/`).**
- **`settings.py`:** `SchedulerSettings` with env prefix `SCHEDULER_` and the field `timezone` (default `UTC`), read from the process environment only (D0-08). This is the scheduler's own zone, never relied on, because every job states its zone (D6-02).
- **`jobs.py`:** `register_jobs(scheduler, app)`, the one place code-defined schedules are declared. It receives the application, so that jobs can be given its resources, such as `app.state.session_factory`. It is empty in the baseline (BE-58, BE-59).
- **`lifespan.py`:** `scheduler_lifespan(app)`:
  1. Creates one `AsyncIOScheduler(timezone=…)` with the default executor and the default memory job store (BE-56, BE-58).
  2. Calls `register_jobs`, which recreates the schedules at every startup.
  3. Starts the scheduler, exposes it as `app.state.scheduler`, and logs `scheduler started` with the registered job IDs.
  4. On exit, runs D6-03.

`create_app` loads `SchedulerSettings`, and its lifespan enters `scheduler_lifespan` last, so it exits first (D0-10). `pyproject.toml` lists `apscheduler` (BE-56).

**D6-02 Explicit-policy registration helper.** `add_job(scheduler, func, trigger, *, id, timezone, max_instances, misfire_grace_time, coalesce, trigger_args, kwargs=None)`:
- All the policy arguments are required keywords (BE-57).
- `trigger` is a built-in trigger alias (`"cron"`, `"interval"`, `"date"`).
- `trigger_args` is an explicit dict of the trigger's own arguments, and `kwargs` are passed to the job function, so no argument is swallowed by accident.
- The helper passes `timezone` into the trigger arguments explicitly, because a trigger built without one silently uses the machine's local zone (E6-03). It sets `replace_existing=True`.
- It registers a coroutine wrapper around `func`, which awaits a coroutine function and runs a plain function with `asyncio.to_thread`. The wrapper counts runs on the event loop and signals when the count of runs in flight reaches zero. A run therefore counts as finished only when APScheduler's task has finished, so shutdown cancels no completed run (E6-11).
- Jobs receive the session factory through `kwargs` and open their own session and transaction with `owned_session(session_factory)` (BE-57).

`AGENTS.md.tmpl` and the README state the rules:
- Register jobs only through this helper, in `jobs.py`.
- Execution stops with the application.
- Interrupted work is not recovered.
- Nothing is queued durably (BE-57).

**D6-03 Graceful shutdown within the budget.** On lifespan exit:
1. `scheduler.pause()`, so no new runs are processed. Running jobs continue (E6-03).
2. Wait until the in-flight count is 0, or until `app.state.work_deadline` passes (D0-10). The final reserve stays free for telemetry.
3. `scheduler.shutdown(wait=False)`.
4. Log `scheduler stopped`, with the number of runs still in flight if the deadline was hit.

A `def` job still running at the work deadline is abandoned by the scheduler. Its worker thread keeps the process alive until the job returns, because Python joins thread-pool workers at exit (E6-06).
- **In a container,** Docker kills the process at `stop_grace_period`, interrupting the work, as PC-03 permits.
- **Under `task dev`,** Ctrl-C waits for the job to finish.

The README and `AGENTS.md.tmpl` say this, and say that jobs must finish well within the budget; longer work belongs elsewhere.

**D6-04 Failure logging.** APScheduler logs a job's exception with `logger.exception` on `apscheduler.executors.default` (E6-05). That logger has no handlers of its own, so the record reaches SP2's structured pipeline and, when it is active, SP5's OTLP export, with no extra code (BE-59).

**D6-05 Feature boundary.** The scheduler is one cohesive feature (D0-06, BE-56). Its code is `backend/app/scheduler/` and its tests are `backend/tests/scheduler/`. It joins the core only at D0-06's integration points:
- `create_app` loads `SchedulerSettings`, and its lifespan enters `scheduler_lifespan` (D6-01);
- `pyproject.toml` lists `apscheduler`;
- `isolated_environment` removes every `SCHEDULER_*` variable;
- the shared suites assert its events: `check:dev`, and the packaged suite's stop test and its check that the release image has no job;
- the README and `AGENTS.md.tmpl` each carry a scheduled-jobs section (D6-02, D6-03).

## 6. Interfaces

- **Produces:**
  - `app.state.scheduler`;
  - `add_job(…)`;
  - `register_jobs(scheduler, app)`;
  - the `scheduler started` and `scheduler stopped` log events, which `check:dev` and the packaged lifecycle tests assert.
- **Consumes:** `owned_session()`, the lifespan composition point and the cleanup deadline.

## 7. Verification

The tests live in `backend/tests/scheduler/`. They register fixture-owned jobs through `add_job` on `app.state.scheduler`, inside a `TestClient` context, so the real lifespan runs. There is no production hook (BE-59).

| Check | Proves |
|---|---|
| The registered job exists, with the timezone, `max_instances`, `misfire_grace_time` and `coalesce` given | BE-57, BE-59 registration |
| An interval job writes a row through `owned_session()` | BE-56, BE-57, BE-59 execution |
| A job whose run outlasts its interval, with `max_instances=1`, has its next run skipped, with a max-instances warning in the structured log | BE-59 overlap |
| Two scenarios. With the scheduler paused past several run times and then resumed, `coalesce=True` gives one run. Separately, a run started later than `misfire_grace_time` is logged as missed. | BE-59 missed-run behaviour |
| After `TestClient` exits, `app.state.scheduler.running` is false and the `scheduler stopped` event was logged | BE-56, BE-59 lifecycle cleanup |
| A job still running when shutdown starts completes and commits, and lifespan exit returns before the cleanup deadline | BE-59 graceful completion |
| A job longer than the budget lets shutdown return at the deadline with an in-flight warning | BE-59 graceful completion |
| A failing job produces one structured ERROR record with a traceback | BE-59 logging |
| `check:dev` sees `scheduler stopped` after Ctrl-C | CI-11 (SP3 owns) |
| The release image contains no test job: the packaged suite lists `app.state.scheduler` jobs through a log line at startup and finds none | BE-59 |

## 8. Requirements

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-56 | Scheduled jobs | APScheduler | Integration | Include APScheduler as a runtime dependency. Run one `AsyncIOScheduler` within the single Uvicorn application process, starting and shutting it down through FastAPI lifespan. Keep scheduler wiring and job registration separate from unrelated application code for straightforward removal. | [AsyncIOScheduler](https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| BE-57 | Scheduled jobs | APScheduler | Scheduling policy | Use built-in triggers and explicitly configure each job’s timezone, overlapping-execution limit, missed-run grace and coalescing policy. Jobs own their database sessions and transactions. Execution stops with the application; do not promise automatic recovery of interrupted work or durable queued execution. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |
| BE-58 | Scheduled jobs | APScheduler | Storage | Recreate code-defined schedules at startup using the default memory job store. Persistent dynamically created schedules are application-specific and are not part of the baseline. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |
| BE-59 | Scheduled jobs | APScheduler | Logging and verification | Send job execution failures through the existing structured logging. In backend integration tests, register a fixture-owned job with the real application scheduler and exercise FastAPI lifespan. Verify registration, actual execution, configured overlap and missed-run behaviour, lifecycle cleanup and graceful completion of an in-flight job within the shutdown budget. Keep the job and its registration in test fixtures, outside the release image; provide no production test-loading hook or demonstration job. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) · [FastAPI lifespan tests](https://fastapi.tiangolo.com/advanced/testing-events/) |

## 9. Evidence

Each claim was checked against APScheduler at tag 3.11.3, which is the current stable release, on 2026-11-26.

- **E6-01** Release status (https://pypi.org/pypi/APScheduler/json). 3.11.3 (2026-06-28) is classified "Production/Stable". 4.x exists only as pre-releases 4.0.0a1–4.0.0a6.
- **E6-02** The executor cancels rather than waits (`src/apscheduler/executors/asyncio.py`).
  ```python
  def shutdown(self, wait=True):
      # There is no way to honor wait=True without converting this method into a coroutine method
      for f in self._pending_futures:
          if not f.done():
              f.cancel()
  ```
  The general user guide says that by default the scheduler "waits until all currently executing jobs are finished". The code above shows that does not hold for this executor.
- **E6-03** `pause()` and trigger timezones (`src/apscheduler/schedulers/base.py`; `triggers/cron/__init__.py`).
  - `pause()`: "This will prevent the scheduler from waking up to do job processing until `resume` is called. It will not however stop any already running job processing."
  - The scheduler injects its zone only when the trigger is given as an alias (`trigger_args.setdefault("timezone", self.timezone)`). A trigger instance built directly without `timezone` falls back to `get_localzone()`.
- **E6-04** How non-coroutine jobs run (`executors/asyncio.py`).
  - "If the job function is a native coroutine function, it is scheduled to be run directly in the event loop as soon as possible. All other functions are run in the event loop's default executor which is usually a thread pool."
  - The call is `f = self._eventloop.run_in_executor(None, run_job, …)`.
- **E6-05** Job failure logging (`executors/base.py`).
  - The executor creates its logger with `self._logger = logging.getLogger(f"apscheduler.executors.{alias}")`.
  - A failing job is logged with `logger.exception('Job "%s" raised an exception', job)`, which records at ERROR level with the traceback.
  - Each skipped run is logged at WARNING: a missed run with `'Run time of job "%s" was missed by %s'`, and a run over the instance cap with `'Execution of job "%s" skipped: maximum number of running instances reached (%d)'`.

- **E6-06** Thread jobs at exit. Read in the CPython 3.15 and Uvicorn 0.54.0 source.
  - Uvicorn runs under `asyncio.Runner`.
  - On close, the Runner calls `loop.shutdown_default_executor(THREAD_JOIN_TIMEOUT)` with a 300 s timeout (`asyncio/runners.py`, `asyncio/constants.py`).
  - Interpreter exit joins `concurrent.futures` thread-pool workers with no timeout (`concurrent/futures/thread.py`, `_python_exit`).
  - Uvicorn's reloader `shutdown()` calls `process.join()` with no timeout (`supervisors/basereload.py`).

- **E6-11** The shutdown race with a thread-side counter, and the coroutine wrapper. This entry is the SP6 plan's, checked on 2026-11-27 with APScheduler 3.11.3 and CPython 3.15.0, and is carried here because D6-02 and §4 cite it.
  - **Source:** `run_job` returns its events after the job function returns and after it logs `executed successfully`. The `run_in_executor` future resolves on the loop only after that, through `call_soon_threadsafe`. `AsyncIOExecutor.shutdown` cancels every future that is `not f.done()` (E6-02). A counter decremented in the worker thread can therefore reach zero, and let shutdown begin, before APScheduler's future for that run has resolved.
  - **Probe, counter in the worker thread:** with two overlapping runs, an interval job taking 0.3 s at 0.1 s intervals with `max_instances=3`, shutdown logged `Error running job fixture-busy` with `CancelledError` after both runs had logged `executed successfully`. This happened once in 42 runs of that scenario and never in 80 runs of a single 0.05 s run.
  - **Probe, the coroutine wrapper:** with the counter on the loop and `def` jobs run through `asyncio.to_thread`, 100 runs of the overlapping scenario and 40 of the single-run scenario logged no ERROR.

## 10. Left to the builder

- **Waiting on in-flight runs:** the exact mechanism, an `asyncio.Event` that the wrapper sets on the event loop, or polling, within the deadline.
- **Test timing:** intervals and pauses short enough for fast tests and stable on CI. Use APScheduler events or polling with timeouts rather than fixed sleeps where possible.
- **Known library details:** `AsyncIOScheduler.shutdown()` only queues the real shutdown on the event loop, so yield to the loop before asserting `running` is false or logging `scheduler stopped`. Futures cancelled at the deadline each log an ERROR "Error running job", which the tests must allow for.
