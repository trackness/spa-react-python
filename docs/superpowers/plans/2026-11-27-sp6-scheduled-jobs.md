# SP6 — Scheduled jobs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The application runs one APScheduler `AsyncIOScheduler` inside its single Uvicorn process. The lifespan starts it and stops it gracefully within the shutdown budget, every job is registered through one helper that requires an explicit timezone, overlap, missed-run and coalescing policy, and job failures land in the existing structured logs.

**Architecture:** A feature package, `backend/app/scheduler/` (D6-01), holds four modules:

- `SchedulerSettings`: the scheduler's own settings;
- `register_jobs`: the one place schedules are declared; it is empty in the baseline;
- `add_job`: the explicit-policy helper, which wraps every job so runs in flight are counted (D6-02);
- `scheduler_lifespan`: the scheduler's lifespan.

SP2's lifespan enters `scheduler_lifespan` after the outbound client, so the scheduler stops first, inside the work part of the cleanup budget (D0-10, D6-03). Tests register fixture-owned jobs on `app.state.scheduler` inside `TestClient`, so the real lifespan runs (BE-59). `check:dev` and the packaged suite assert the scheduler's start and stop events.

**Tech Stack:** APScheduler 3.x (`AsyncIOScheduler`, the built-in `cron`, `interval` and `date` triggers, the default `AsyncIOExecutor` and `MemoryJobStore`), asyncio (`asyncio.Event`, `asyncio.to_thread`), pydantic-settings with `zoneinfo.ZoneInfo`, structlog's standard-library integration, pytest with Starlette's `TestClient`, Docker Compose, Task, and SP2–SP5's stack (CPython 3.15, uv, FastAPI, Uvicorn, SQLAlchemy 2.1).

**Designs:** the umbrella design `docs/superpowers/specs/2026-11-26-spa-react-python-design.md` and this sub-project's design `docs/superpowers/specs/2026-11-26-sp6-scheduled-jobs-design.md`. The plans are the source of truth: where this plan departs from a design, follow the plan. Before starting, read both designs and the "Interfaces for later sub-projects" sections of the SP1–SP5 plans. This plan implements what the designs decide and cites their decisions and evidence by ID. In one place, verifying the selected releases showed that the design's wording needed a change to deliver its outcome: plain `def` jobs run through `asyncio.to_thread` inside the helper's coroutine wrapper (Task 2). The plan keeps the outcome and says what it does instead, and D6-02 records it.

**Prerequisite:** SP5 (Observability) implemented and verified, following the order D0-02 fixes (SP1 → SP2 → SP3 → SP4 → SP5 → SP6 → SP7 → SP8). This plan starts from SP5's finished state, in which all of the following pass:

- SP2's `create_app` and its lifespan composition point, with the deadlines recorded at shutdown;
- SP5's telemetry lifespan, entered first;
- SP3's `task dev` and `check:dev`;
- SP4's image, `task image:check` (Playwright `5 passed`, the contract tests, pytest `10 passed`) and `task verify:image`;
- SP1's `task test` and `task verify`.

## Global Constraints

These bind every task. The umbrella's cross-cutting decisions apply throughout:

- D0-01: SP6 owns BE-56, BE-57, BE-58 and BE-59. As D0-11's table assigns, it also completes CI-10 and CI-11, which SP3 owns: the scheduler started and stopped by the lifespan under `task dev` and on Ctrl-C. It also finishes the scheduler parts of PC-03 and PC-31 that SP4's handoff left outstanding. Those four units stay SP3's and SP4's.
- D0-02: SP6 starts from SP5's finished state and keeps every earlier check green. `task test`, `task verify`, `task --dir template check` and `task --dir template image:check` pass at the end of every task.
- D0-11: acceptance runs through the application's own tasks in output that the template materializes: `task verify` (setup and check) and `task verify:image` (setup and `image:check`). The handoff lists the checks run, their results, and every verification not yet possible, with its consequence (IC-05).
- D0-12: this plan adds one runtime dependency, `apscheduler`, with `uv add` in Task 1. It is the then-current stable release of the 3.x line, the line the design selects; 4.x existed only as pre-releases when the design was written (E6-01). It is verified against that release's documentation and source and recorded in `backend/pyproject.toml` and `backend/uv.lock`. The plan names no version beyond CPython 3.15. The versions in its Evidence are observations, not pins.
- D0-13: every ID resolves.

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| IN-01 |  |  |  | These requirements define the reusable template repository [`trackness/spa-react-python`](https://github.com/trackness/spa-react-python) and the React SPA and FastAPI application it generates. The backend, frontend and production container requirements apply to the generated application. The template repository also supplies the initializer and runs its own pull-request checks. |  |
| IC-01 |  |  |  | Support project creation and local development on macOS and Linux. Verify dependency setup, development server startup and shutdown, and project checks on both operating systems. Run each backend and frontend suite once per supported development operating system; do not repeat those suites for production-image architecture smoke tests. Cross-platform verification runs in the project's CI (Continuous integration › Checks); a contributor verifies locally on their own operating system. |  |
| IC-02 |  |  |  | Use the current stable release of every tool, runtime, library, base image, GitHub Action and CI runner, verified when it is selected, and the current recommended configuration and APIs of each. Keep them mutually compatible so new projects start on a supported stack. |  |
| IC-03 |  |  |  | Across the entire project, follow the official conventions for the tools and versions in use, including how they work together. When maintainers document an integration, use that pattern. When they provide no guidance for a combination, prefer established practice demonstrated in maintained projects using the same tools. Depart from an applicable convention only when there is a concrete reason specific to the project. |  |
| IC-04 |  |  |  | Verify technical claims before relying on them. This applies to package and API availability, version compatibility, configuration, integration patterns and runtime behaviour. Neither these requirements nor their reference links constitute verification. Check upstream documentation for the versions actually selected, and exercise behaviour through the required tests. Record resolved versions in the project’s normal dependency files. |  |
| IC-05 |  |  |  | Do not substitute assumptions, recollection, passing unrelated tests or an intention to check later for verification. Do not describe anything as verified unless you performed the relevant check. In the implementation handoff, identify the checks performed and their results, and state any verification you could not complete and its consequence. Do not claim completion while required verification remains outstanding. |  |
| IC-06 |  |  |  | Treat agreed requirements as binding. If verification reveals an error, contradiction or unsupported requirement, report the evidence and proposed correction before deviating. Do not silently omit functionality, weaken checks or introduce a workaround merely to complete the implementation. |  |
| IC-07 |  |  |  | Implement features as cohesive modules with explicit integration points and limited coupling. Apply this across the backend, frontend, development tooling and deployment configuration. A consuming project must be able to remove an unneeded feature by deleting its implementation and tests and adjusting its documented wiring, configuration and dependencies, without rewriting unrelated features. Keep feature-specific settings, routes, UI, tasks and deployment entries easy to identify. Follow each tool’s normal integration patterns; do not introduce a generic plugin framework, custom dependency container or generation-option matrix solely to make features removable. |  |
| CI-14 | Development | Taskfile | Task discovery | Give public tasks descriptions so `task --list` shows a developer or agent what each does. | [Task guide](https://taskfile.dev/docs/guide/) |

Project-wide rules that follow from these:

- **Prerequisites for the implementer:** the same as SP4 and SP5: git, Task, uv, pnpm, and Docker with Compose 2.24.0 or later. Port 8000 must be free while `image:check` runs. Nothing new.
- **Commands:** every command in this plan is one command, run from the repository root.
  - Backend commands use `uv run --directory template/backend …` or `uv add --directory template/backend …`.
  - Application tasks use `task --dir template …`.
  - Commit messages follow Conventional Commits 1.0.0.
- **Sentinels (D0-04):** SP6 adds no sentinel text. Nothing it writes contains `spa-template` or `SPA Template` in any letter case.
- **Tests:** SP2's rules hold: test modules never import each other or `conftest.py`, and shared behaviour is a fixture.
  - Every job a test registers is defined in `backend/tests/scheduler/` and registered there with `add_job` on `app.state.scheduler`, and its ID starts with `fixture-`. The application contains no test job and no hook that loads one (BE-59).
  - SP2's autouse `isolated_environment` additionally removes every `SCHEDULER_*` variable (Task 1), so a developer's settings never change a result.
- **Typing:** a function decorated with `@asynccontextmanager` is annotated `-> AsyncGenerator[...]`. ty 0.0.112 reports `-> AsyncIterator[...]` there as deprecated, and `ty check` exits non-zero on that warning (E6-16, E2-22).
- **Formatting:** code blocks fix content, not layout; run `task --dir template format` before `task --dir template check`.
- **Commits:** each task ends green: `task --dir template check`, `task test`, `task verify` and `task --dir template image:check`.

## Review Focus

These are the inputs the designs imply but no unit's own check exercises, ordered by how likely they are to bite a developer who adds a job or an operator who stops the container. Each line names the test that pins it.

- **A misspelt zone,** in `SCHEDULER_TIMEZONE` or in a job's `timezone` (for example `Europe/Londn`): startup must stop and name it, never fall back to UTC or to the machine's zone. Pinned by `test_an_unknown_zone_stops_create_app` (Task 1) and `test_a_misspelt_job_zone_is_refused_at_registration` (Task 2).
- **An argument in the wrong place:** a `timezone` inside `trigger_args`, or a job keyword the function does not take. Registration must refuse it with `TypeError` rather than swallow it or fail only when the job first runs. The counting wrapper hides the function's signature from APScheduler's own check (E6-09), so `add_job` binds the keywords itself. Pinned by `test_registration_refuses_arguments_that_would_be_swallowed` (Task 2).
- **A job that fails on every run,** for example against a table that a migration renamed: each failure must be exactly one ERROR record with its traceback, and the job must stay scheduled, with no retry storm and no silent unscheduling. Pinned by `test_a_job_that_fails_every_run_logs_each_failure_once_and_stays_scheduled` (Task 2).
- **A run that falls due while shutdown is waiting for another,** because the interval is shorter than a run: no new run may start once shutdown begins, or the scheduler never reaches zero runs in flight before the deadline. Pinned by `test_no_run_starts_once_shutdown_begins` (Task 3), which fails when `pause()` is left out (E6-17).
- **A run that finishes just as shutdown cancels pending work:** it must not be logged as an error. With a counter kept in the worker thread, a probe logged a false `Error running job … CancelledError` once in 42 runs (E6-11). The coroutine wrapper (Task 2) removes that window. `test_a_run_in_flight_at_shutdown_completes_and_commits_before_the_deadline` (Task 3) asserts that a clean shutdown logs no ERROR record.

## File structure

Paths are relative to `template/`.

| Path | Responsibility | Task |
|---|---|---|
| `backend/app/scheduler/__init__.py`, `backend/app/scheduler/settings.py` | The package; `SchedulerSettings` (D6-01) | 1 |
| `backend/app/scheduler/jobs.py` | `register_jobs`, empty in the baseline (D6-01) | 1, 2 |
| `backend/app/scheduler/lifespan.py` | `scheduler_lifespan`: start, and the graceful stop (D6-01, D6-03) | 1, 2, 3 |
| `backend/app/scheduler/registration.py` | `Scheduler`, `TRIGGERS`, `add_job` (D6-02, D6-03) | 2, 3 |
| `backend/app/main.py` | The settings line, the lifespan entry and their imports | 1 |
| `backend/pyproject.toml`, `backend/uv.lock` | The `apscheduler` dependency | 1 |
| `backend/tests/conftest.py` | The isolation block in `isolated_environment` | 1 |
| `backend/tests/scheduler/test_lifespan.py` | Lifecycle and settings | 1 |
| `backend/tests/scheduler/conftest.py`, `backend/tests/scheduler/test_jobs.py` | The `wait_for` fixture; registration, execution, overlap, missed runs, failures | 2 |
| `backend/tests/scheduler/test_shutdown.py` | Graceful completion within the budget | 3 |
| `backend/tests/workflow/test_dev.py` | `check:dev`'s scheduler assertions | 4 |
| `backend/tests/packaged/test_packaged.py` | The stop test's scheduler assertion and the no-job check | 4 |
| `README.md`, `AGENTS.md.tmpl` | The `## Scheduled jobs` sections | 5 |

---

### Task 1: The scheduler in the application lifespan

**Decisions:**

- D6-01: the `backend/app/scheduler/` package, `SchedulerSettings`, `register_jobs`, `scheduler_lifespan`'s three entry steps, and the `create_app` and `pyproject.toml` lines.
- D6-03: steps 1, 3 and 4 of the exit; Task 3 adds step 2.
- D0-06, D6-05: one feature package, `backend/app/scheduler/` with its tests in `backend/tests/scheduler/`, joined to the core only at D0-06's integration points.
- D0-08: a feature settings class with its own `SCHEDULER_` prefix, read from the process environment (into which SP2's `get_settings()` loads `backend/.env` in development), loaded and validated by `create_app`.
- D0-10: the scheduler is entered after the outbound client, so it exits first.
- D0-12: dependency selection.
- D2-01: the lifespan composition point.
- D2-06: APScheduler's records reach the one structured pipeline.
- D5-01: telemetry is entered first and exits last.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-56 | Scheduled jobs | APScheduler | Integration | Include APScheduler as a runtime dependency. Run one `AsyncIOScheduler` within the single Uvicorn application process, starting and shutting it down through FastAPI lifespan. Keep scheduler wiring and job registration separate from unrelated application code for straightforward removal. | [AsyncIOScheduler](https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| BE-58 | Scheduled jobs | APScheduler | Storage | Recreate code-defined schedules at startup using the default memory job store. Persistent dynamically created schedules are application-specific and are not part of the baseline. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |

**Files:**

- Create: `template/backend/app/scheduler/__init__.py` (empty), `template/backend/app/scheduler/settings.py`, `template/backend/app/scheduler/jobs.py`, `template/backend/app/scheduler/lifespan.py`, `template/backend/tests/scheduler/test_lifespan.py`
- Modify: `template/backend/pyproject.toml`, `template/backend/uv.lock`, `template/backend/app/main.py`, `template/backend/tests/conftest.py`

**Interfaces:**

- Consumes:
  - From SP2: `create_app`, `lifespan` and its `AsyncExitStack`; `app.state.settings`; the `settings`, `app` and `logs` fixtures; and the autouse `isolated_environment`.
  - From SP5: the telemetry lifespan, entered first.
- Produces:
  - The runtime dependency `apscheduler`, in `dependencies`.
  - `app.scheduler.settings.SchedulerSettings(BaseSettings)`:
    - `model_config = SettingsConfigDict(env_prefix="SCHEDULER_")`;
    - one field, `timezone: ZoneInfo = ZoneInfo("UTC")`, read from `SCHEDULER_TIMEZONE`;
    - pydantic validates the zone name, so an unknown or empty value fails with `invalid timezone` (E6-13).
  - In `create_app`, `app.state.scheduler_settings = SchedulerSettings()`, right after the core settings are stored on `app.state`. An invalid value therefore stops `create_app` (D0-08, BE-13).
  - `app.scheduler.jobs.register_jobs(scheduler: AsyncIOScheduler, app: FastAPI) -> None`, whose body is only the docstring "Declare the application's code-defined schedules here, each with `add_job`; they are recreated at every startup." It receives the application, so jobs can be given its resources. Task 2 changes the annotation to `Scheduler`.
  - `app.scheduler.lifespan.scheduler_lifespan(app: FastAPI) -> AsyncGenerator[None]`, an `@asynccontextmanager`:
    - It uses a module-level `logger = structlog.get_logger(__name__)`.
    - It imports `jobs` as `from app.scheduler import jobs` and calls `jobs.register_jobs(...)`, so a test can replace it, as SP4's `serve` does with the launcher.
    - Entry:
      1. `scheduler = AsyncIOScheduler(timezone=app.state.scheduler_settings.timezone)`, with the default executor and the default memory job store (BE-56, BE-58).
      2. `jobs.register_jobs(scheduler, app)`.
      3. `scheduler.start()`, then `app.state.scheduler = scheduler`, then `logger.info("scheduler started", jobs=[job.id for job in scheduler.get_jobs()])`.
    - Then it yields.
    - Exit, after the `yield`, as in SP2's `lifespan`:
      1. `scheduler.pause()`.
      2. `scheduler.shutdown(wait=False)`.
      3. `await asyncio.sleep(0)`, with the comment that `AsyncIOScheduler.shutdown` only queues the real shutdown on the loop (E6-07).
      4. `logger.info("scheduler stopped")`.
  - In SP2's `lifespan`, `await stack.enter_async_context(scheduler_lifespan(app))`, right after the outbound client is entered. The scheduler therefore exits first, then the client, then telemetry (D0-10).
  - In `tests/conftest.py`, this block at the end of `isolated_environment`:

```python
    for name in [name for name in os.environ if name.startswith("SCHEDULER_")]:
        monkeypatch.delenv(name)
```

- [ ] **Step 1: Add the dependency**

Run: `uv add --directory template/backend apscheduler`

Expected: the newest stable 3.x release is added to `dependencies`, and `tzlocal` arrives with it. uv excludes pre-releases. If the release it resolves is 4.x, stop and report it with the evidence and a proposed correction before going on (IC-06): 4.x replaces the 3.x API that this plan and the design rely on (E6-01).

Run: `uv tree --directory template/backend --no-dev --depth 1`

Expected: `apscheduler` is listed among the runtime dependencies (BE-56, BT-03).

- [ ] **Step 2: Write the failing tests** in `template/backend/tests/scheduler/test_lifespan.py`

```python
from zoneinfo import ZoneInfo

import pytest
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.scheduler.settings import SchedulerSettings


def test_the_lifespan_runs_one_scheduler_that_stops_with_it(app, logs):
    with TestClient(app):
        scheduler = app.state.scheduler
        assert isinstance(scheduler, AsyncIOScheduler)
        assert scheduler.running
        assert scheduler.get_jobs() == []  # the baseline declares no job (BE-59)
    assert not scheduler.running
    events = [(record["event"], record.get("jobs")) for record in logs() if record["logger"] == "app.scheduler.lifespan"]
    assert events == [("scheduler started", []), ("scheduler stopped", None)]


def test_the_scheduler_zone_defaults_to_utc_and_follows_scheduler_timezone(settings, monkeypatch):
    assert SchedulerSettings().timezone == ZoneInfo("UTC")
    monkeypatch.setenv("SCHEDULER_TIMEZONE", "Europe/London")
    app = create_app(settings)
    with TestClient(app):
        assert app.state.scheduler.timezone == ZoneInfo("Europe/London")
    app.state.engine.dispose()


def test_an_unknown_zone_stops_create_app(settings, monkeypatch):
    monkeypatch.setenv("SCHEDULER_TIMEZONE", "Europe/Londn")
    with pytest.raises(ValidationError, match="timezone"):
        create_app(settings)
```

What the tests prove:

- The first test proves BE-56's single scheduler, started and stopped through the lifespan, and BE-58's startup registration with nothing declared.

- [ ] **Step 3: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/scheduler/test_lifespan.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.scheduler'`.

- [ ] **Step 4: Implement the package, the `create_app` line, the lifespan entry and the isolation block**

Implement them exactly as the Interfaces block gives them. `app/scheduler/__init__.py` is empty.

- [ ] **Step 5: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/scheduler/test_lifespan.py -v`

Expected: all three pass.

- [ ] **Step 6: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. `ty check` accepts `AsyncGenerator[None]` (E6-16), `check:api` shows no diff because no route was added, and `check:dev` still passes.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: Playwright `5 passed`, the contract tests passing, and pytest `10 passed`. The image now installs `apscheduler` and runs the scheduler.

- [ ] **Step 7: Commit**

```bash
git add template/backend/pyproject.toml template/backend/uv.lock template/backend/app/scheduler template/backend/app/main.py template/backend/tests/conftest.py template/backend/tests/scheduler/test_lifespan.py
```

```bash
git commit -m "feat(scheduler): run one AsyncIOScheduler in the application lifespan"
```

---

### Task 2: The explicit-policy registration helper

**Decisions:**

- D6-02: `add_job`'s required policy keywords; built-in triggers built with the job's own zone; `replace_existing=True`; the counting wrapper; jobs that own their sessions.
- D6-04: failures and skipped runs reach the structured pipeline through APScheduler's own loggers, with no extra code (E6-05).
- D6-01: `register_jobs` is the one place schedules are declared, and it runs at every startup.
- D2-07: `owned_session(factory)` for work outside a request.
- D2-06: one pipeline for standard-library records.
- D0-14: the tests write `owners` rows.
- D0-06: the tests live under `backend/tests/scheduler/`.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-57 | Scheduled jobs | APScheduler | Scheduling policy | Use built-in triggers and explicitly configure each job’s timezone, overlapping-execution limit, missed-run grace and coalescing policy. Jobs own their database sessions and transactions. Execution stops with the application; do not promise automatic recovery of interrupted work or durable queued execution. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |
| BE-58 | Scheduled jobs | APScheduler | Storage | Recreate code-defined schedules at startup using the default memory job store. Persistent dynamically created schedules are application-specific and are not part of the baseline. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |
| BE-59 | Scheduled jobs | APScheduler | Logging and verification | Send job execution failures through the existing structured logging. In backend integration tests, register a fixture-owned job with the real application scheduler and exercise FastAPI lifespan. Verify registration, actual execution, configured overlap and missed-run behaviour, lifecycle cleanup and graceful completion of an in-flight job within the shutdown budget. Keep the job and its registration in test fixtures, outside the release image; provide no production test-loading hook or demonstration job. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) · [FastAPI lifespan tests](https://fastapi.tiangolo.com/advanced/testing-events/) |

**Files:**

- Create: `template/backend/app/scheduler/registration.py`, `template/backend/tests/scheduler/conftest.py`, `template/backend/tests/scheduler/test_jobs.py`
- Modify: `template/backend/app/scheduler/lifespan.py`, `template/backend/app/scheduler/jobs.py`

**Interfaces:**

- Consumes:
  - From Task 1: `scheduler_lifespan`, `jobs.register_jobs` and `app.state.scheduler`.
  - From SP2: `owned_session`, `app.state.session_factory`, `app.owners.models.Owner`, and the `app`, `settings`, `logs` and `sessions` fixtures.
- Produces:
  - `app.scheduler.registration.Scheduler(AsyncIOScheduler)`. It adds only the in-flight count to APScheduler's class:
    - `__init__(self, *, timezone: ZoneInfo) -> None` calls `super().__init__(timezone=timezone)` and sets `self.in_flight = 0` and `self._idle = asyncio.Event()`.
    - `in_flight: int` is the number of job runs executing now.
    - `async track(self, run: Coroutine[Any, Any, Any]) -> Any` is given in Step 3.
  - `app.scheduler.registration.TRIGGERS: dict[str, Callable[..., BaseTrigger]] = {"cron": CronTrigger, "date": DateTrigger, "interval": IntervalTrigger}`.
  - `app.scheduler.registration.add_job(scheduler: Scheduler, func: Callable[..., Any], trigger: Literal["cron", "date", "interval"], *, id: str, timezone: str, max_instances: int, misfire_grace_time: int | None, coalesce: bool, trigger_args: Mapping[str, Any], kwargs: Mapping[str, Any] | None = None) -> Job`, given in Step 3.
    - Every policy argument is a required keyword (BE-57).
    - `timezone` is an IANA name.
    - `misfire_grace_time` is a positive whole number of seconds, or `None` for no limit; APScheduler rejects anything else (E6-08).
  - `scheduler_lifespan` constructs `Scheduler(timezone=app.state.scheduler_settings.timezone)` in place of `AsyncIOScheduler(...)`, and `jobs.register_jobs` is annotated `(scheduler: Scheduler, app: FastAPI) -> None`.
  - The fixture `wait_for` in `tests/scheduler/conftest.py` returns `until(condition: Callable[[], object], timeout: float = 5) -> None`. It polls `condition` every 0.02 s and calls `pytest.fail("timed out waiting for the scheduler")` at the timeout. Tests wait on observable outcomes, not fixed sleeps (design §10).

- [ ] **Step 1: Write the fixture and the failing tests**

Write `tests/scheduler/conftest.py` with the `wait_for` fixture from the Interfaces block. Then `tests/scheduler/test_jobs.py`:

```python
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.main import create_app
from app.owners.models import Owner
from app.scheduler import jobs
from app.scheduler.registration import Scheduler, add_job


def noop() -> None:
    pass


def fail() -> None:
    raise RuntimeError("job failed on purpose")


def add_scheduled_owner(session_factory: sessionmaker[Session], ran: threading.Event) -> None:
    with owned_session(session_factory) as session:
        session.add(Owner(name=f"Scheduled {uuid.uuid4()}"))
    ran.set()


def test_a_job_is_registered_with_its_explicit_policy(app):
    with TestClient(app):
        add_job(app.state.scheduler, noop, "cron", id="fixture-nightly", timezone="Pacific/Auckland", max_instances=2, misfire_grace_time=300, coalesce=False, trigger_args={"hour": 2, "minute": 30})
        job = app.state.scheduler.get_job("fixture-nightly")
    assert job is not None
    assert (job.trigger.timezone, job.max_instances, job.misfire_grace_time, job.coalesce) == (ZoneInfo("Pacific/Auckland"), 2, 300, False)
    assert (job.next_run_time.tzinfo, job.next_run_time.hour, job.next_run_time.minute) == (ZoneInfo("Pacific/Auckland"), 2, 30)
    assert job.name == "noop"


@pytest.mark.parametrize(
    ("trigger_args", "kwargs"),
    [({"seconds": 1, "timezone": "UTC"}, None), ({"seconds": 1}, {"unexpected": 1})],
    ids=["zone-in-trigger-args", "unknown-job-argument"],
)
def test_registration_refuses_arguments_that_would_be_swallowed(app, trigger_args, kwargs):
    with TestClient(app):
        with pytest.raises(TypeError):
            add_job(app.state.scheduler, noop, "interval", id="fixture-refused", timezone="UTC", max_instances=1, misfire_grace_time=1, coalesce=True, trigger_args=trigger_args, kwargs=kwargs)
        assert app.state.scheduler.get_job("fixture-refused") is None


def test_a_misspelt_job_zone_is_refused_at_registration(app):
    with TestClient(app):
        with pytest.raises(ZoneInfoNotFoundError):
            add_job(app.state.scheduler, noop, "cron", id="fixture-misspelt", timezone="Europe/Londn", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"hour": 2})
        assert app.state.scheduler.get_job("fixture-misspelt") is None


def test_code_defined_schedules_are_recreated_at_every_startup(app, settings, monkeypatch):
    def register(scheduler: Scheduler, application: FastAPI) -> None:
        add_job(scheduler, noop, "interval", id="fixture-code-defined", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"hours": 1})

    monkeypatch.setattr(jobs, "register_jobs", register)
    with TestClient(app):
        add_job(app.state.scheduler, noop, "interval", id="fixture-added-at-run-time", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"hours": 1})
        assert {job.id for job in app.state.scheduler.get_jobs()} == {"fixture-code-defined", "fixture-added-at-run-time"}
    restarted = create_app(settings)
    with TestClient(restarted):
        assert [job.id for job in restarted.state.scheduler.get_jobs()] == ["fixture-code-defined"]
    restarted.state.engine.dispose()


def test_a_run_counts_as_in_flight_until_it_returns(app, wait_for):
    started, release = threading.Event(), threading.Event()

    def hold() -> None:
        started.set()
        release.wait(timeout=5)

    with TestClient(app):
        add_job(app.state.scheduler, hold, "date", id="fixture-held", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={})
        assert started.wait(timeout=5)
        assert app.state.scheduler.in_flight == 1
        release.set()
        wait_for(lambda: app.state.scheduler.in_flight == 0)


def test_an_interval_job_writes_through_its_own_session_off_the_event_loop(app, sessions):
    ran = threading.Event()
    with TestClient(app):
        add_job(app.state.scheduler, add_scheduled_owner, "interval", id="fixture-writer", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"seconds": 0.2}, kwargs={"session_factory": app.state.session_factory, "ran": ran})
        assert ran.wait(timeout=5)
    assert sessions.outcomes
    assert set(sessions.outcomes) == {"commit"}
    assert all(any(session is closed for closed in sessions.closed) for session in sessions.begun)
    assert sessions.on_event_loop == 0
    with owned_session(app.state.session_factory) as session:
        names = session.scalars(select(Owner.name)).all()
    assert names
    assert all(name.startswith("Scheduled ") for name in names)


def test_a_run_that_outlasts_its_interval_has_its_next_run_skipped(app, logs, wait_for):
    active: list[int] = []
    peak: list[int] = []

    def slow() -> None:
        active.append(1)
        peak.append(len(active))
        time.sleep(0.5)
        active.pop()

    def skipped() -> list[dict]:
        return [record for record in logs() if "maximum number of running instances reached" in record["event"]]

    with TestClient(app):
        add_job(app.state.scheduler, slow, "interval", id="fixture-slow", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"seconds": 0.1})
        wait_for(skipped)
    warning = skipped()[0]
    assert (warning["logger"], warning["level"]) == ("apscheduler.scheduler", "warning")
    assert warning["event"].endswith("skipped: maximum number of running instances reached (1)")
    assert max(peak) == 1


def test_a_backlog_of_missed_runs_is_coalesced_into_one(app, wait_for):
    calls = {"coalesced": 0, "each": 0}

    def count(key: str) -> None:
        calls[key] += 1

    with TestClient(app):
        scheduler = app.state.scheduler
        scheduler.pause()
        start = datetime.now(UTC) + timedelta(seconds=0.1)
        for key, coalesce in (("coalesced", True), ("each", False)):
            add_job(scheduler, count, "interval", id=f"fixture-{key}", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=coalesce, trigger_args={"seconds": 0.1, "start_date": start, "end_date": start + timedelta(seconds=0.25)}, kwargs={"key": key})
        time.sleep(0.6)  # the three run times, start to start + 0.2 s, all pass while paused
        assert calls == {"coalesced": 0, "each": 0}
        scheduler.resume()
        wait_for(lambda: calls == {"coalesced": 1, "each": 3})
        assert scheduler.get_jobs() == []


def test_a_run_started_later_than_its_grace_is_logged_as_missed(app, logs, wait_for):
    ran = threading.Event()

    def run() -> None:
        ran.set()

    def missed() -> list[dict]:
        return [record for record in logs() if "was missed by" in record["event"]]

    with TestClient(app):
        add_job(app.state.scheduler, run, "date", id="fixture-late", timezone="UTC", max_instances=1, misfire_grace_time=1, coalesce=True, trigger_args={"run_date": datetime.now(UTC) - timedelta(seconds=5)})
        wait_for(missed)
    (warning,) = missed()
    assert (warning["logger"], warning["level"]) == ("apscheduler.executors.default", "warning")
    assert not ran.is_set()


def test_a_job_that_fails_every_run_logs_each_failure_once_and_stays_scheduled(app, logs, wait_for):
    def errors() -> list[dict]:
        return [record for record in logs() if record["level"] == "error"]

    with TestClient(app):
        add_job(app.state.scheduler, fail, "interval", id="fixture-failing", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={"seconds": 0.1})
        wait_for(lambda: len(errors()) >= 2)
        assert app.state.scheduler.get_job("fixture-failing") is not None
        seen = errors()
    assert all(record["logger"] == "apscheduler.executors.default" for record in seen)
    assert all(record["event"].startswith('Job "fail (trigger: interval[') and record["event"].endswith('" raised an exception') for record in seen)
    assert all("RuntimeError: job failed on purpose" in record["exception"] for record in seen)
```

What each test proves, against the design's §7:

- **Registration:** the explicit timezone, `max_instances`, `misfire_grace_time` and `coalesce`. The scheduler's own zone is UTC, so a 02:30 run in Auckland proves the job's zone drives the schedule (BE-57).
- **Refusals:** an argument in the wrong place and a misspelt zone (Review Focus).
- **Recreation:** schedules declared in `register_jobs` come back with every new application, and one added at run time does not, so nothing persists (BE-58).
- **The in-flight count:** it covers a run from its start to its return.
- **Actual execution:** a write through `owned_session()`, in its own committed and closed session, off the event loop (BE-56, BE-57, BE-59).
- **Overlap:** a run skipped with the structured max-instances warning, and never two runs at once.
- **Missed runs, two scenarios:** a backlog coalesced into one run while the uncoalesced twin runs once per missed time, and a run later than its grace logged as missed and not run.
- **Failure logging:** each failure is one structured ERROR record with its traceback, and the job stays scheduled (D6-04).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/scheduler/test_jobs.py -v`

Expected: collection fails with `ModuleNotFoundError: No module named 'app.scheduler.registration'`.

- [ ] **Step 3: Implement `Scheduler`, `TRIGGERS` and `add_job` in `app/scheduler/registration.py`, and switch the lifespan and `register_jobs` to `Scheduler`**

The count and the wrapper decide when a run is finished, so here they are:

```python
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


def add_job(scheduler, func, trigger, *, id, timezone, max_instances, misfire_grace_time, coalesce, trigger_args, kwargs=None):  # annotated as in the Interfaces block
    inspect.signature(func).bind(**(kwargs or {}))  # the wrapper hides func's signature from APScheduler's own check
    call = func if inspect.iscoroutinefunction(func) else functools.partial(asyncio.to_thread, func)

    @functools.wraps(func)
    async def counted(**job_kwargs: Any) -> Any:
        return await scheduler.track(call(**job_kwargs))

    return scheduler.add_job(
        counted,
        TRIGGERS[trigger](**trigger_args, timezone=timezone),
        kwargs=kwargs,
        id=id,
        max_instances=max_instances,
        misfire_grace_time=misfire_grace_time,
        coalesce=coalesce,
        replace_existing=True,
    )
```

Why the code has this shape:

- **One coroutine wrapper for every job.** APScheduler schedules it as a task on the event loop (E6-09). An `async def` job is awaited directly. A plain `def` job runs through `asyncio.to_thread`, which uses the loop's default thread pool, the same one the executor would have used (E6-04, E6-09), so synchronous SQLAlchemy work stays off the loop (BE-21).
  - The count therefore changes only on the event loop and needs no lock.
  - A run counts as finished only when APScheduler's own task has finished. A count kept in the worker thread reached zero before the executor's future resolved, and shutdown then cancelled that future and logged a false ERROR (E6-11, D6-02).
- **The trigger is built here,** as an instance of the built-in class, with the job's own `timezone`.
  - `trigger_args` therefore reach only the trigger, never `scheduler.add_job`'s own keywords.
  - A `timezone` inside `trigger_args` fails with `TypeError: … got multiple values for keyword argument 'timezone'`.
  - The scheduler's zone is never injected (E6-03, E6-08).
- **`inspect.signature(func).bind(...)`** restores the refusal of unknown job keywords, because APScheduler checks the wrapper's `**job_kwargs` signature, which accepts anything (E6-09).
- **`functools.wraps`** keeps the job's name in APScheduler's log lines.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/scheduler -v`

Expected: all pass. `test_lifespan.py` still passes with the subclass, because `Scheduler` is an `AsyncIOScheduler`.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. Ruff accepts `add_job`'s ten parameters and its `id` parameter (E6-16).

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/scheduler template/backend/tests/scheduler/conftest.py template/backend/tests/scheduler/test_jobs.py
```

```bash
git commit -m "feat(scheduler): register jobs only with an explicit timezone, overlap, missed-run and coalescing policy"
```

---

### Task 3: Graceful shutdown within the budget

**Decisions:**

- D6-03: pause; wait until no run is in flight or `work_deadline` passes; `shutdown(wait=False)`; log, with the count still in flight.
- D6-02: the in-flight count comes from the wrapper.
- D0-10: the scheduler's wait ends at `work_deadline`, which leaves the final 5 s to telemetry.
- D5-01: telemetry still flushes whatever the scheduler logged, the over-budget warning included.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-56 | Scheduled jobs | APScheduler | Integration | Include APScheduler as a runtime dependency. Run one `AsyncIOScheduler` within the single Uvicorn application process, starting and shutting it down through FastAPI lifespan. Keep scheduler wiring and job registration separate from unrelated application code for straightforward removal. | [AsyncIOScheduler](https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| BE-59 | Scheduled jobs | APScheduler | Logging and verification | Send job execution failures through the existing structured logging. In backend integration tests, register a fixture-owned job with the real application scheduler and exercise FastAPI lifespan. Verify registration, actual execution, configured overlap and missed-run behaviour, lifecycle cleanup and graceful completion of an in-flight job within the shutdown budget. Keep the job and its registration in test fixtures, outside the release image; provide no production test-loading hook or demonstration job. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) · [FastAPI lifespan tests](https://fastapi.tiangolo.com/advanced/testing-events/) |

**Files:**

- Create: `template/backend/tests/scheduler/test_shutdown.py`
- Modify: `template/backend/app/scheduler/registration.py`, `template/backend/app/scheduler/lifespan.py`

**Interfaces:**

- Consumes:
  - From Task 2: `Scheduler.in_flight`, `Scheduler.track`, `add_job` and the `wait_for` fixture.
  - From SP2: `app.state.work_deadline`, `app.state.shutdown_deadline` and `TELEMETRY_RESERVE` in `app.main`. SP2's lifespan records both deadlines from `app.state.settings.shutdown_cleanup_timeout` when shutdown begins, so a test may lower that value on the `app` fixture's settings before it enters `TestClient`.
- Produces:
  - `Scheduler.wait_for_runs(self, deadline: float) -> int`, a coroutine given in Step 3. It returns the number of runs still in flight; `deadline` is a `time.monotonic()` value.
  - The exit sequence of `scheduler_lifespan`:
    1. `scheduler.pause()`.
    2. `in_flight = await scheduler.wait_for_runs(app.state.work_deadline)`.
    3. `scheduler.shutdown(wait=False)`.
    4. `await asyncio.sleep(0)`.
    5. `logger.warning("scheduler stopped", in_flight=in_flight)` when runs remain, otherwise `logger.info("scheduler stopped")`.

- [ ] **Step 1: Write the failing tests** in `template/backend/tests/scheduler/test_shutdown.py`

```python
import asyncio
import threading
import time
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.main import TELEMETRY_RESERVE
from app.owners.models import Owner
from app.scheduler.registration import add_job


def add_owner(session_factory: sessionmaker[Session], name: str) -> None:
    with owned_session(session_factory) as session:
        session.add(Owner(name=name))


def add_owner_slowly(session_factory: sessionmaker[Session], started: threading.Event, name: str) -> None:
    started.set()
    time.sleep(0.5)
    add_owner(session_factory, name)


async def add_owner_slowly_async(session_factory: sessionmaker[Session], started: threading.Event, name: str) -> None:
    started.set()
    await asyncio.sleep(0.5)
    await asyncio.to_thread(add_owner, session_factory, name)


def block(started: threading.Event) -> None:
    started.set()
    time.sleep(2)


async def block_async(started: threading.Event) -> None:
    started.set()
    await asyncio.sleep(60)


def test_no_run_starts_once_shutdown_begins(app, wait_for):
    starts: list[float] = []

    def busy() -> None:
        starts.append(time.monotonic())
        time.sleep(0.3)

    with TestClient(app):
        add_job(app.state.scheduler, busy, "interval", id="fixture-busy", timezone="UTC", max_instances=3, misfire_grace_time=30, coalesce=False, trigger_args={"seconds": 0.1})
        wait_for(lambda: len(starts) >= 2)
    shutdown_began = app.state.shutdown_deadline - app.state.settings.shutdown_cleanup_timeout
    assert all(start < shutdown_began for start in starts)


@pytest.mark.parametrize("job", [add_owner_slowly, add_owner_slowly_async], ids=["def", "async-def"])
def test_a_run_in_flight_at_shutdown_completes_and_commits_before_the_deadline(app, logs, job):
    started = threading.Event()
    with TestClient(app):
        add_job(app.state.scheduler, job, "date", id="fixture-in-flight", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={}, kwargs={"session_factory": app.state.session_factory, "started": started, "name": "Finished in flight"})
        assert started.wait(timeout=5)
    assert time.monotonic() < app.state.work_deadline
    with owned_session(app.state.session_factory) as session:
        assert session.scalars(select(Owner.name)).all() == ["Finished in flight"]
    (stopped,) = [record for record in logs() if record["event"] == "scheduler stopped"]
    assert stopped["level"] == "info"
    assert "in_flight" not in stopped
    assert [record for record in logs() if record["level"] == "error"] == []


@pytest.mark.parametrize("job", [block, block_async], ids=["def", "async-def"])
def test_a_run_longer_than_the_budget_lets_shutdown_return_at_the_deadline(app, logs, job):
    app.state.settings.shutdown_cleanup_timeout = int(TELEMETRY_RESERVE) + 1  # whole seconds; the work deadline falls 1 s after shutdown begins
    started = threading.Event()
    with TestClient(app):
        add_job(app.state.scheduler, job, "date", id="fixture-too-long", timezone="UTC", max_instances=1, misfire_grace_time=30, coalesce=True, trigger_args={}, kwargs={"started": started})
        assert started.wait(timeout=5)
        stopping = time.time()
    (stopped,) = [record for record in logs() if record["event"] == "scheduler stopped"]
    assert (stopped["level"], stopped["in_flight"]) == ("warning", 1)
    assert 1 <= datetime.fromisoformat(stopped["timestamp"]).timestamp() - stopping < 2
    assert not app.state.scheduler.running
```

What the tests prove:

- **The first test** pins step 1 of D6-03 (Review Focus). Without `pause()`, runs keep starting during the wait and the test fails (E6-17).
- **The in-flight test,** for a `def` and an `async def` job, proves BE-59's graceful completion. The run that is executing when shutdown begins commits its row. The scheduler then stops with nothing in flight and no ERROR, and the lifespan returns before the work deadline, so well before the cleanup deadline.
- **The over-budget test** proves the bound. `scheduler stopped` is a warning that counts one run, it is logged at the work deadline (1 s after shutdown began here), and the scheduler is stopped.
  - The test compares the record's UTC timestamp with a wall-clock reading. It does not time `TestClient`'s exit, because for the `def` job `TestClient` returns only when the abandoned thread does (about 2 s here, E6-12). That is the in-process face of D6-03's note that such a job keeps the process alive.
  - The cancelled runs each log an ERROR from `apscheduler.executors.default`, which the test leaves alone (design §10).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run --directory template/backend pytest tests/scheduler/test_shutdown.py -v`

Expected: the in-flight and over-budget tests FAIL. Task 1's exit shuts the scheduler down at once, so:

- the `def` run is cancelled with an ERROR `Job "add_owner_slowly … raised an exception` carrying `CancelledError`;
- the `async def` run never commits its row;
- the over-budget record has no `in_flight` (`KeyError: 'in_flight'`) (E6-17).

`test_no_run_starts_once_shutdown_begins` already passes, because Task 1 pauses before it shuts down, and it must keep passing.

- [ ] **Step 3: Implement `wait_for_runs` and the waiting exit**

The design's bound depends on `wait_for_runs`, so here it is:

```python
    async def wait_for_runs(self, deadline: float) -> int:
        await asyncio.sleep(0)  # runs submitted before the pause take their first step, so they are counted
        while self.in_flight and (remaining := deadline - time.monotonic()) > 0:
            self._idle.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._idle.wait(), remaining)
        return self.in_flight
```

- **The first `sleep(0)`:** a run APScheduler submitted just before the pause is a task that has not started yet. It is queued ahead of this coroutine, so one loop iteration lets it enter `track`, and it is counted rather than cancelled with time still in the budget.
- **No lost wake-up:** `track` and the waiter both run on the loop, so the count cannot change between the check and the wait.
- **The exit sequence:** write it as the Interfaces block gives it.
  - A `def` job still running at the deadline is abandoned by the scheduler, and its thread keeps the process alive until it returns, because interpreter exit joins thread-pool workers (D6-03, E6-06).
  - An `async def` job is cancelled.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest tests/scheduler -v`

Expected: all pass. The `def` over-budget case takes about 2 s, and the whole directory about 7 s on the machine the probes used.

- [ ] **Step 5: Run the checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

Run: `task --dir template image:check`

Expected: as in Task 1 Step 6. SP4's stop test still finishes within the budget.

- [ ] **Step 6: Commit**

```bash
git add template/backend/app/scheduler/registration.py template/backend/app/scheduler/lifespan.py template/backend/tests/scheduler/test_shutdown.py
```

```bash
git commit -m "feat(scheduler): let in-flight jobs finish before the work deadline at shutdown"
```

---

### Task 4: Scheduler checks in `check:dev` and the packaged suite

**Decisions:**

- D6-01: shared suites assert the `scheduler started` and `scheduler stopped` events.
- D6-03: the stop runs inside the container's budget.
- D3-14: `check:dev`, and `test_dev.py`'s `output()`.
- D4-08: the pytest `packaged` suite runs in file order, and each test leaves the service running and healthy.
- D4-02: one process, which migrates before it starts the launcher.
- D0-10: the budget the stop must meet.
- D0-11: SP6 completes CI-10 and CI-11.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| CI-10 | Development | Contributor startup | Development processes | `task dev` performs the same preparation as needed, starts Vite and Uvicorn with reload, with the scheduler managed by the application lifespan, and prints the browser URL. | [Task guide](https://taskfile.dev/docs/guide/) |
| CI-11 | Development | Contributor startup | Process shutdown | Ctrl-C stops Vite and Uvicorn and cleans up the scheduler through application lifespan. | [Task guide](https://taskfile.dev/docs/guide/) |
| PC-03 | Deployment | Container | Shutdown | Run the settings-aware Uvicorn launcher as the container’s main process, without a separate worker or process supervisor. Use FastAPI lifespan to shut down the scheduler and application resources. Set an explicit Compose `stop_grace_period` that exceeds the configured application shutdown budget, including job completion and telemetry flushing; work exceeding that budget may be interrupted. | [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) · [Uvicorn shutdown](https://uvicorn.dev/server-behavior/#graceful-process-shutdown) · [Compose shutdown grace](https://docs.docker.com/reference/compose-file/services/#stop_grace_period) |
| PC-31 | Deployment | Compose | Service definition | Ship a one-service `compose.yaml` in generated projects. After successful migrations, run the web application with its in-process scheduler. | [Compose application model](https://docs.docker.com/compose/intro/compose-application-model/) |
| BE-56 | Scheduled jobs | APScheduler | Integration | Include APScheduler as a runtime dependency. Run one `AsyncIOScheduler` within the single Uvicorn application process, starting and shutting it down through FastAPI lifespan. Keep scheduler wiring and job registration separate from unrelated application code for straightforward removal. | [AsyncIOScheduler](https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| BE-59 | Scheduled jobs | APScheduler | Logging and verification | Send job execution failures through the existing structured logging. In backend integration tests, register a fixture-owned job with the real application scheduler and exercise FastAPI lifespan. Verify registration, actual execution, configured overlap and missed-run behaviour, lifecycle cleanup and graceful completion of an in-flight job within the shutdown budget. Keep the job and its registration in test fixtures, outside the release image; provide no production test-loading hook or demonstration job. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) · [FastAPI lifespan tests](https://fastapi.tiangolo.com/advanced/testing-events/) |

CI-10 and CI-11 stay SP3's units, and PC-03 and PC-31 stay SP4's. This task finishes their scheduler parts, which SP3's and SP4's handoffs left outstanding.

PC-03's "job completion" inside the budget cannot be exercised against the release image, because BE-59 keeps every job out of it. PC-04 hands in-flight completion to BE-59, which Task 3 verifies against the same lifespan and budget. Here the image proves the rest: its scheduler starts with no job, and it stops through the lifespan within the budget.

**Files:**

- Modify: `template/backend/tests/workflow/test_dev.py`, `template/backend/tests/packaged/test_packaged.py`

**Interfaces:**

- Consumes:
  - From SP3: `output()` in `test_task_dev_serves_the_first_page_and_stops_on_ctrl_c`.
  - From SP4: the `compose` and `inspect` fixtures, `json`, `UP`, `test_the_started_service_is_healthy` and `test_an_intentional_stop_finishes_within_the_shutdown_budget`.
  - From Tasks 1 and 3: the `scheduler started` and `scheduler stopped` events.
- Produces:
  - In `test_dev.py`, two assertions.
    - `assert "scheduler started" in output()` goes right after `wait_until(lambda: healthy(f"{url}/healthz"), 60, output)`. The reloader's worker answers `/healthz` only after its lifespan startup, and each record is flushed as it is written.
    - `assert "scheduler stopped" in output()` goes right after `assert "Application shutdown complete." in output()`.
    - APScheduler's own `Scheduler started` is capitalized, so the first assertion matches only the application's event.
  - In `test_an_intentional_stop_finishes_within_the_shutdown_budget`, two lines: one before `compose("stop")` and one after the existing `Application shutdown complete.` assertion (Step 2).
  - A test, `test_the_release_image_runs_its_scheduler_with_no_jobs`, placed right after `test_the_started_service_is_healthy`. pytest's packaged count becomes 11.

- [ ] **Step 1: Add the `check:dev` assertions** to `template/backend/tests/workflow/test_dev.py`, as the Interfaces block places them.

- [ ] **Step 2: Add the packaged assertions** to `template/backend/tests/packaged/test_packaged.py`

In the stop test, insert right after the existing `shutdowns = …` line:

```python
    scheduler_stops = compose("logs", "--no-log-prefix", "app").count("scheduler stopped")
```

Insert right after its `… .count("Application shutdown complete.") == shutdowns + 1` assertion:

```python
    assert compose("logs", "--no-log-prefix", "app").count("scheduler stopped") == scheduler_stops + 1
```

Insert right after `test_the_started_service_is_healthy`:

```python
def test_the_release_image_runs_its_scheduler_with_no_jobs(compose):
    lines = compose("logs", "--no-log-prefix", "app").splitlines()
    records = [json.loads(line) for line in lines if line.startswith("{")]
    started = [record for record in records if record["event"] == "scheduler started"]
    assert started
    assert all(record["jobs"] == [] for record in started)
```

`compose logs --no-log-prefix` prints each line the container wrote, unchanged, so each JSON record parses (E6-15).

- The stop assertion proves PC-03's "Use FastAPI lifespan to shut down the scheduler" inside the measured budget, which SP4's assertions keep below `stop_grace_period`.
- The new test proves PC-31's in-process scheduler in the one service, which `app.serve` starts only after migrations succeed (D4-02). It also proves BE-59's "outside the release image": the image's scheduler starts with no job.

- [ ] **Step 3: Prove the assertions fail without the scheduler**

In `template/backend/app/main.py`, delete the line `await stack.enter_async_context(scheduler_lifespan(app))`.

Run: `uv run --directory template/backend pytest -m workflow --no-cov -v`

Expected: `test_task_dev_serves_the_first_page_and_stops_on_ctrl_c` FAILS at `assert "scheduler started" in output()`.

Run: `task --dir template image:check`

Expected: pytest FAILS in `test_the_release_image_runs_its_scheduler_with_no_jobs` (`assert started`) and in `test_an_intentional_stop_finishes_within_the_shutdown_budget`, at the `scheduler stopped` count. The deferred `down --volumes` still cleans up.

Run: `git restore template/backend/app/main.py`

Record both failures for the handoff.

- [ ] **Step 4: Run them to see them pass**

Run: `uv run --directory template/backend pytest -m workflow --no-cov -v`

Expected: both workflow tests pass (CI-10, CI-11). The `task dev` log in pytest's temporary directory shows `scheduler started` among the worker's startup lines. After `task: Signal received: "interrupt"` it shows `Paused scheduler job processing`, `Scheduler has been shut down`, `scheduler stopped` and `Application shutdown complete.`, in that order (E6-14).

Run: `task --dir template image:check`

Expected: Playwright `5 passed`, the contract tests passing, then pytest `11 passed`; the deferred `down --volumes` cleans up.

- [ ] **Step 5: Run the template checks**

Run: `task --dir template format`

Run: `task --dir template check`

Expected: all pass. The packaged suite is deselected, and `check:dev` includes the new assertions.

Run: `task test`

Expected: all pass, `2 deselected`.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 6: Commit**

```bash
git add template/backend/tests/workflow/test_dev.py template/backend/tests/packaged/test_packaged.py
```

```bash
git commit -m "test(scheduler): check the scheduler starts and stops under task dev and in the packaged image"
```

---

### Task 5: Scheduled-jobs documentation

**Decisions:**

- D6-02: the rules in the README and `AGENTS.md.tmpl`.
- D6-03: what stopping does, and that longer work belongs elsewhere.
- D6-01: `SCHEDULER_TIMEZONE`.
- D3-15: the README's and `AGENTS.md.tmpl`'s structure.
- D2-15: each feature's settings are described in its own section.
- D4-07: `## Deployment` stays as SP4 wrote it.
- D5-08: `## Telemetry` stays as written; the scheduler's section follows it.

**Requirements:**

| ID | Category | Component | Aspect | Requirement | References |
|---|---|---|---|---|---|
| BE-56 | Scheduled jobs | APScheduler | Integration | Include APScheduler as a runtime dependency. Run one `AsyncIOScheduler` within the single Uvicorn application process, starting and shutting it down through FastAPI lifespan. Keep scheduler wiring and job registration separate from unrelated application code for straightforward removal. | [AsyncIOScheduler](https://apscheduler.readthedocs.io/en/3.x/modules/schedulers/asyncio.html) · [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/) |
| BE-57 | Scheduled jobs | APScheduler | Scheduling policy | Use built-in triggers and explicitly configure each job’s timezone, overlapping-execution limit, missed-run grace and coalescing policy. Jobs own their database sessions and transactions. Execution stops with the application; do not promise automatic recovery of interrupted work or durable queued execution. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |
| BE-58 | Scheduled jobs | APScheduler | Storage | Recreate code-defined schedules at startup using the default memory job store. Persistent dynamically created schedules are application-specific and are not part of the baseline. | [APScheduler user guide](https://apscheduler.readthedocs.io/en/3.x/userguide.html) |

**Files:**

- Modify: `template/README.md`, `template/AGENTS.md.tmpl` (never hard-wrapped)

**Interfaces:**

- Consumes:
  - Every name and behaviour from Tasks 1–4.
  - SP2's `## Configuration` with `### Shutdown budget`.
  - SP4's `## Deployment`.
  - SP5's `## Telemetry` in both files.
- Produces:
  - README `## Scheduled jobs`, with `### Adding a job`, `### Failures and missed runs`, `### Stopping` and `### Scheduler settings`.
  - `AGENTS.md.tmpl` `## Scheduled jobs`.

- [ ] **Step 1: Write `## Scheduled jobs`** in `template/README.md`, between `## Telemetry` and `## Updating toolchain versions`

1. **Introduction (BE-56, BE-58):**
   - The application runs one APScheduler `AsyncIOScheduler` inside its single Uvicorn process. The application lifespan starts and stops it, under `task dev` and in the container alike, and there is no separate scheduler process.
   - Schedules are declared in code, in `register_jobs` in `backend/app/scheduler/jobs.py`, and recreated at every start in APScheduler's in-memory job store. Nothing about them is stored, so a schedule added while the application runs is gone after a restart. Persisting schedules created at run time is application-specific and not included.
   - The baseline declares no jobs.
2. **`### Adding a job`** (BE-57):
   - Give one example as a code block:
     - imports `from fastapi import FastAPI`, `from sqlalchemy.orm import Session, sessionmaker`, `from app.db import owned_session` and `from app.scheduler.registration import Scheduler, add_job`;
     - a plain `def nightly_cleanup(session_factory: sessionmaker[Session]) -> None` whose body is `with owned_session(session_factory) as session:` followed by `...`;
     - and `register_jobs(scheduler: Scheduler, app: FastAPI) -> None` calling `add_job(scheduler, nightly_cleanup, "cron", id="nightly-cleanup", timezone="Europe/London", max_instances=1, misfire_grace_time=600, coalesce=True, trigger_args={"hour": 3, "minute": 15}, kwargs={"session_factory": app.state.session_factory})`.
   - Then one bullet per argument:
     - `trigger`: APScheduler's built-in `"cron"`, `"interval"` or `"date"`. `trigger_args` holds that trigger's own arguments, for example `{"hour": 3}` or `{"minutes": 30}`.
     - `timezone`: the IANA zone the trigger computes run times in. Every job states its own, and the scheduler's own zone is never used for it. A misspelt zone stops startup.
     - `max_instances`: how many runs of the job may overlap. A run that would exceed it is skipped, with a warning.
     - `misfire_grace_time`: how many whole seconds late a run may still start, or `None` for no limit. A later run is skipped and logged as missed.
     - `coalesce`: when several run times were missed, for example because the event loop was busy, `True` runs the job once for all of them and `False` once for each.
     - `kwargs`: passed to the job. Pass `app.state.session_factory`, and open the job's own session and transaction with `owned_session(session_factory)`: committed on success, rolled back on error, always closed. Never hand a request's session to a job.
     - Plain `def` jobs run in a worker thread, off the event loop, so synchronous database work is safe. An `async def` job runs on the event loop and must not block it.
     - `add_job` refuses a keyword the job does not take, and a `timezone` inside `trigger_args`.
3. **`### Failures and missed runs`** (BE-59):
   - An exception in a job is logged once, at `error` with its traceback, by the `apscheduler.executors.default` logger. It appears in the same JSON lines as every other log, and in the OTLP log export when that is on.
   - The job stays scheduled and runs again at its next time; nothing retries it.
   - Skipped and missed runs are `warning` records.
4. **`### Stopping`** (BE-57, D6-03):
   - When the server stops, it first drains requests, and the scheduler keeps running meanwhile. Then the scheduler stops starting runs and waits for the ones in progress until 5 seconds before the cleanup budget ends, that is `SHUTDOWN_CLEANUP_TIMEOUT` − 5 seconds (10 by default). It then shuts down and logs `scheduler stopped`, with `in_flight` set to the runs it gave up on.
   - Execution stops with the application. An interrupted run is not resumed or retried, and nothing is queued durably.
   - An `async def` job still running at that point is cancelled. A `def` job cannot be, so its thread keeps the process alive until it returns:
     - Ctrl-C under `task dev` waits for it, and so does every code reload, which restarts the scheduler too (E6-14);
     - in a container, Docker kills the process at `stop_grace_period` (30 s), interrupting the work.
   - Keep every run well within the budget; longer work belongs in a separate worker or service.
5. **`### Scheduler settings`:** a table with columns Variable, Default and Purpose, and one row: `SCHEDULER_TIMEZONE`, `UTC`, the scheduler's own zone, an IANA name such as `Europe/London`. Jobs never rely on it, because each states its own; an unknown name stops startup. Then one sentence: it is read like the core settings, from the process environment: in development the application loads `backend/.env` into it, and in a deployment Compose supplies it from `.env` beside `compose.yaml`.

- [ ] **Step 2: Write the agent section**

In `template/AGENTS.md.tmpl`, after `## Telemetry`, add `## Scheduled jobs`:

- Register every job with `add_job` from `app.scheduler.registration`, inside `register_jobs` in `backend/app/scheduler/jobs.py`, giving `timezone`, `max_instances`, `misfire_grace_time` and `coalesce` explicitly. Never call the scheduler's own `add_job`, create another scheduler, or configure a persistent job store.
- Jobs take `app.state.session_factory` through `kwargs` and own their session and transaction with `owned_session(session_factory)`.
- Prefer plain `def` jobs. An `async def` job must not block the event loop.
- Execution stops with the application: interrupted work is not recovered, and nothing is queued durably. Keep each run well within the shutdown budget; the scheduler waits at most `SHUTDOWN_CLEANUP_TIMEOUT` − 5 seconds. Move longer work elsewhere.
- Test jobs live in `backend/tests/scheduler/` and are registered with `add_job` on `app.state.scheduler` inside a `TestClient` context. Never add a demonstration job, or any production hook that loads test jobs.

- [ ] **Step 3: Review both sections**

Read both sections once against Steps 1 and 2; every item must be present, with each paragraph and list item on one line.

- [ ] **Step 4: Run the template checks**

Run: `task test`

Expected: all pass, `2 deselected`. The rendered README and `AGENTS.md` contain no stray sentinel text.

Run: `task verify`

Expected: `1 passed`.

- [ ] **Step 5: Commit**

```bash
git add template/README.md template/AGENTS.md.tmpl
```

```bash
git commit -m "docs: explain scheduling jobs, their failures and shutdown"
```

---

### Task 6: SP6 acceptance and handoff

**Decisions:**

- D0-11: acceptance through `task verify` and `task verify:image` in initialized output; SP6 completes CI-10 and CI-11; the handoff.
- D1-08: `task verify` runs `setup` and `check`.
- D4-08: `task verify:image` runs `setup` and `image:check`.

- [ ] **Step 1: Run the initializer tests**

Run: `task test`

Expected: all pass, `2 deselected`.

- [ ] **Step 2: Run both acceptance gates**

Run: `task verify`

Expected: `1 passed`. The streamed output comes from the application initialized with the maximum-length, non-ASCII identifiers. It shows the backend suite with `tests/scheduler/`, and `check:dev` with its scheduler assertions.

Run: `task verify:image`

Expected: `1 passed`, with Playwright `5 passed`, the contract tests and pytest `11 passed` against the initialized application's image.

- [ ] **Step 3: Run the packaged checks in the template checkout**

Run: `task --dir template image:check`

Expected: as in Task 4 Step 4.

- [ ] **Step 4: Check discovery**

Run: `task --dir template --list`

Expected: exactly SP5's list. SP6 adds no task (CI-14).

- [ ] **Step 5: Write the handoff** (IC-05), as this sub-project's final report and the pull request's description if one is opened. Include:
  - **Checks run:** each command from Steps 1–4, Task 1 Step 1, Task 3 Step 2 and Task 4 Steps 3 and 4, with its observed result line, the operating system, and the Docker engine and CPU architecture.
  - **Completed from earlier handoffs:**
    - CI-10 and CI-11: `check:dev` sees `scheduler started` while `task dev` serves, and `scheduler stopped` after Ctrl-C.
    - The scheduler part of PC-03: the packaged stop logs one more `scheduler stopped`, within the budget.
    - The scheduler part of PC-31: the image's single service runs its scheduler, with no job, after migrations.
  - **Outstanding verification, each with its consequence:**
    - **PC-03, job completion inside the container:** the release image has no job (BE-59), so an in-flight run during `docker compose stop` is not exercised. In-flight completion is verified in process, against the same lifespan, deadlines and launcher-independent code (Task 3), and the container's stop is verified with the scheduler running (Task 4).
    - **D6-03, a `def` job past the work deadline:** that such a job keeps the process alive, so that Ctrl-C and reloads wait for it and Docker kills it at `stop_grace_period`, rests on E6-06, E6-12 and E6-14. No `task dev` or container run exercises it, because no job exists outside the tests.
    - **BE-59 timing on CI:** the scheduler tests use 0.1–0.5 s intervals with 5 s waits. They ran only on this machine; SP8 runs them on both operating systems.
    - **IC-01 and the second architecture:** only the contributor's operating system and the native architecture were exercised. Linux and the other architecture run in CI from SP8.

## Interfaces for later sub-projects

These names are fixed; SP7 and SP8 plans reuse them exactly.

- **The `app.scheduler` package** (`template/backend/app/scheduler/`):
  - `settings.SchedulerSettings`: `SCHEDULER_TIMEZONE`, default `UTC`, read from the process environment only.
  - `registration.Scheduler`: an `AsyncIOScheduler` with `in_flight`, `track(run)` and `wait_for_runs(deadline)`.
  - `registration.TRIGGERS`.
  - `registration.add_job(scheduler, func, trigger, *, id, timezone, max_instances, misfire_grace_time, coalesce, trigger_args, kwargs=None) -> Job`.
  - `jobs.register_jobs(scheduler, app)`, empty in the baseline.
  - `lifespan.scheduler_lifespan(app)`.
- **Application state:** `app.state.scheduler`, a started `Scheduler` once the lifespan has started and a stopped one after it ends; `app.state.scheduler_settings`.
- **Lifespan composition (D0-10):** SP2's `AsyncExitStack` enters telemetry (SP5), then the outbound client (SP2), then the scheduler (SP6), and unwinds them in reverse.
  - A later feature whose resources the jobs use enters before the scheduler.
  - The scheduler's wait ends at `app.state.work_deadline`.
- **Log events:**
  - `scheduler started` (info, with `jobs`, the registered IDs) and `scheduler stopped` (info, or warning with `in_flight` when the work deadline was reached), on the `app.scheduler.lifespan` logger.
  - From APScheduler itself:
    - `Job "<name> (trigger: …)" raised an exception` (error, with `exception`) and `Run time of job "…" was missed by …` (warning), on `apscheduler.executors.default`;
    - `Execution of job "…" skipped: maximum number of running instances reached (<n>)` (warning), on `apscheduler.scheduler`.
- **Test fixtures and placement:**
  - `backend/tests/scheduler/` holds `conftest.py` (the `wait_for` fixture), `test_lifespan.py`, `test_jobs.py` and `test_shutdown.py`. These are the APScheduler integration tests that CI-02 includes, run by `backend:test`.
  - `isolated_environment` removes every `SCHEDULER_*` variable. A feature settings class that `create_app` builds, as SP7's `AuthSettings` will be, needs the same deletion for its own prefix.
- **Shared suites:** `check:dev` has two scheduler assertions. The packaged suite has two scheduler lines in SP4's stop test and `test_the_release_image_runs_its_scheduler_with_no_jobs`, so pytest's packaged count is 11.
- **Dependencies for SP8:** `apscheduler` in `backend/pyproject.toml`, with `tzlocal` arriving through it. An update to APScheduler 4.x is a different API (E6-01), not a routine bump.
- **Documentation:** README `## Scheduled jobs` (`### Adding a job`, `### Failures and missed runs`, `### Stopping`, `### Scheduler settings`); `AGENTS.md.tmpl` `## Scheduled jobs`.

## Evidence

The design's evidence entries E6-01, E6-02, E6-03, E6-04, E6-05 and E6-06, and the earlier plan's E2-22, are cited above without re-verification. PyPI's JSON still listed APScheduler 3.11.3 (uploaded 2026-06-28, "Development Status :: 5 - Production/Stable") as the latest release on 2026-11-27, with 4.0.0a6 the newest 4.x pre-release.

The entries below cover the claims this plan adds. Each was checked on 2026-11-27 on macOS (arm64) with CPython 3.15.0, uv 0.13.1, APScheduler 3.11.3 (tzlocal 5.4.5), FastAPI 0.165.0, Starlette 1.10.0, anyio 4.16.0, Uvicorn 0.54.0, pydantic 2.14.4, pydantic-settings 2.16.3, SQLAlchemy 2.1.9, structlog 26.1.0, httpx2 2.16.2, pytest 9.2.0, Ruff 0.17.6 and ty 0.0.112; with Docker Engine 29.8.2 (`linux/arm64`), Docker Compose v5.5.0, and `python:3.15-slim-trixie` (CPython 3.15.2).

The probes ran in a throwaway project that reproduced the SP2 and SP5 seams the plan relies on:

- `Settings` built explicitly in tests, never from a `.env` file;
- the structlog pipeline with JSON lines;
- SP2's `logs` and `sessions` fixtures;
- an SQLite engine with `autocommit=False` and `owned_session`;
- a lifespan on an `AsyncExitStack` that enters the outbound client, then the scheduler, and records `shutdown_deadline` and `work_deadline` after the `yield`.

Tables were created with `create_all` rather than Alembic. Every probe container and network was removed afterwards. The versions are observations, not pins (D0-12).

**E6-07** Scheduler calls from another thread, and the queued shutdown.

- **Source,** `apscheduler/schedulers/asyncio.py`:
  - `run_in_event_loop` wraps a method as `self._eventloop.call_soon_threadsafe(wrapped)`, and decorates both `wakeup` and `_shutdown`.
  - `start()` begins `if not self._eventloop or self._eventloop.is_closed(): self._eventloop = asyncio.get_running_loop()`.
  - `shutdown(self, wait=True)` raises `SchedulerNotRunningError` when the scheduler is not running, and otherwise only calls `self._shutdown(wait)`. `running` therefore stays true until the loop runs the queued call.
- **Source,** `apscheduler/schedulers/base.py`:
  - `pause()` sets `STATE_PAUSED` and logs "Paused scheduler job processing". Its docstring says: "It will not however stop any already running job processing."
  - `resume()` sets `STATE_RUNNING` and calls `self.wakeup()`.
  - `_process_jobs` returns `None` while paused ("Scheduler is paused -- not processing jobs").
  - `add_job` adds the job under `self._jobstores_lock`, and `_real_add_job` calls `self.wakeup()` only `if self.state == STATE_RUNNING`.
  - The scheduler can therefore be paused and given jobs from the test thread.
- **Probe:** after `scheduler.shutdown(wait=False)` and one `await asyncio.sleep(0)`, `running` was false. The log read `Paused scheduler job processing`, `Scheduler has been shut down`, `scheduler stopped`.

**E6-08** Job policy: APScheduler's implicit defaults and its validation.

- **Source,** `BaseScheduler._configure`: `self._job_defaults = {"misfire_grace_time": asint(job_defaults.get("misfire_grace_time", 1)), "coalesce": asbool(job_defaults.get("coalesce", True)), "max_instances": asint(job_defaults.get("max_instances", 1))}`, and `self.timezone = astimezone(config.pop("timezone", None)) or get_localzone()`. A job registered without a policy silently gets a 1 s grace, coalescing and one instance, which is why every policy keyword of `add_job` is required.
- **Source,** `Job._modify`:
  - `misfire_grace_time` raises "misfire_grace_time must be either None or a positive integer";
  - `max_instances` raises "max_instances must be a positive integer";
  - `coalesce` is passed through `bool(...)`;
  - the name defaults to `get_callable_name(func)`.
- **Source,** `BaseScheduler.add_job(self, func, trigger=None, args=None, kwargs=None, id=None, name=None, misfire_grace_time=undefined, coalesce=undefined, max_instances=undefined, next_run_time=undefined, jobstore="default", executor="default", replace_existing=False, **trigger_args)`. `_create_trigger` returns a `BaseTrigger` instance unchanged, and only for an alias runs `trigger_args.setdefault("timezone", self.timezone)`.
- **Source, the triggers:**
  - `CronTrigger.__init__` and `IntervalTrigger.__init__` both take `timezone=None`. `IntervalTrigger` sets `start_date = start_date or (datetime.now(self.timezone) + self.interval)` and stops at `end_date`.
  - `DateTrigger.__init__(self, run_date=None, timezone=None)` sets `timezone = astimezone(timezone) or get_localzone()`, and uses `datetime.now(timezone)` when `run_date` is `None`.
  - `util.astimezone` returns `timezone.utc` for `"UTC"`, `ZoneInfo(obj)` for any other string, and a `ZoneInfo` unchanged.
- **Probe:**
  - `add_job(..., "cron", timezone="Pacific/Auckland", trigger_args={"hour": 2, "minute": 30})` on a UTC scheduler registered `noop (trigger: cron[hour='2', minute='30'], next run at: 2026-11-28 02:30:00 NZDT)`.
  - `timezone="Europe/Londn"` raised `ZoneInfoNotFoundError: 'No time zone found with key Europe/Londn'` (a `KeyError` subclass), and no job was registered.

**E6-09** Wrapping, and APScheduler's own argument check.

- **Source,** `apscheduler/util.py`:
  - `check_callable_args` uses `sig = signature(func, follow_wrapped=False)`.
  - Lines 28–31 read `if sys.version_info < (3, 14): from asyncio import iscoroutinefunction` and `else: from inspect import iscoroutinefunction`.
  - `iscoroutinefunction_partial` decides the path: `executors/asyncio.py` sends a coroutine function to `self._eventloop.create_task(run_coroutine_job(...))` and anything else to `self._eventloop.run_in_executor(None, run_job, ...)`.
- **Probe:**
  - `scheduler.add_job(counted, "interval", seconds=60, kwargs={"unexpected": 1}, id=…)` with a wrapper `counted(**job_kwargs)` was accepted.
  - `inspect.signature(noop).bind(unexpected=1)` raised `TypeError: got an unexpected keyword argument 'unexpected'`.
  - `IntervalTrigger(**{"seconds": 1, "timezone": "UTC"}, timezone="UTC")` raised `TypeError: apscheduler.triggers.interval.IntervalTrigger() got multiple values for keyword argument 'timezone'`.
  - The wrapped job's name was `noop`.
- **Probe, a `def` job through the wrapper:** a failing job's traceback ran from `run_coroutine_job` through `counted` and `track` to `asyncio/threads.py`, line 26, in `to_thread`, `return await loop.run_in_executor(None, func_call)`. It then went through `concurrent/futures/thread.py` to the job's own frame and `RuntimeError: job failed on purpose`. The `sessions` fixture counted no session begun on the event loop.

**E6-10** Scheduling behaviour.

- **Source,** `BaseScheduler._process_jobs`:
  - `run_times = job._get_run_times(now)`, then `run_times = run_times[-1:] if run_times and job.coalesce else run_times`.
  - On `MaxInstancesReachedError` it calls `self._logger.warning('Execution of job "%s" skipped: maximum number of running instances reached (%d)', job, job.max_instances)`, with `self._logger` defaulting to `getLogger("apscheduler.scheduler")`.
  - A job with no next fire time is removed.
- **Source,** `executors/base.py`:
  - `run_job` and `run_coroutine_job` both skip a run when `datetime.now(timezone.utc) - run_time > timedelta(seconds=job.misfire_grace_time)`, logging `'Run time of job "%s" was missed by %s'`. Both log `logger.exception('Job "%s" raised an exception', job)` for any `BaseException`, `CancelledError` included.
  - `_run_job_error` logs `"Error running job %s"` and dispatches no event.
- **Probes:**
  - **Coalescing:** two jobs, each with three run times inside a pause, called `{"coalesced": 1, "each": 3}` after `resume()`, and both were then removed.
  - **Overlap:** a 0.5 s job on a 0.1 s interval with `max_instances=1` produced `{'event': 'Execution of job "…slow (trigger: interval[0:00:00.100000], …)" skipped: maximum number of running instances reached (1)', 'level': 'warning', 'logger': 'apscheduler.scheduler', …}`, and never ran twice at once.
  - **Missed run:** a date run 5 s in the past, with a 1 s grace, produced `{'event': 'Run time of job "…run (trigger: date[…])" was missed by 0:00:05.000452', 'level': 'warning', 'logger': 'apscheduler.executors.default', …}`, and the job did not run.
  - **Failures:** a job failing on a 0.1 s interval produced one ERROR record per run from `apscheduler.executors.default`, each with `RuntimeError: job failed on purpose` in `exception`, and no other ERROR. The job was still scheduled after two failures.

**E6-11** The shutdown race with a thread-side counter, and the coroutine wrapper.

- **Source:**
  - `run_job` returns its events after the job function returns and after it logs `executed successfully`.
  - The `run_in_executor` future resolves on the loop only after that, through `call_soon_threadsafe`.
  - `AsyncIOExecutor.shutdown` cancels every future that is `not f.done()` (E6-02).
  - A counter decremented in the worker thread can therefore reach zero, and let shutdown begin, before APScheduler's future for that run has resolved.
- **Probe, counter in the worker thread:** with two overlapping runs, an interval job taking 0.3 s at 0.1 s intervals with `max_instances=3`, shutdown logged `Error running job fixture-busy` with `CancelledError` after both runs had logged `executed successfully`. This happened once in 42 runs of that scenario and never in 80 runs of a single 0.05 s run.
- **Probe, the coroutine wrapper:** with the counter on the loop and `def` jobs run through `asyncio.to_thread`, 100 runs of the overlapping scenario and 40 of the single-run scenario logged no ERROR.

**E6-12** `TestClient` returns only when an abandoned thread job does.

- **Source,** Starlette `testclient.py` line 559: `self.portal = portal = stack.enter_context(anyio.from_thread.start_blocking_portal(**self.async_backend))`.
- **Source,** anyio `from_thread.start_blocking_portal`: it runs the event loop in a new thread and ends with `thread.join()`. `_backends/_asyncio.py` lines 113–114 read `if sys.version_info >= (3, 11): from asyncio import Runner`.
- **Source,** CPython 3.15 `asyncio/runners.py`: `Runner.close()` runs `loop.run_until_complete(loop.shutdown_default_executor(constants.THREAD_JOIN_TIMEOUT))`, and `asyncio/constants.py` line 34 sets `THREAD_JOIN_TIMEOUT = 300`.
- **Probe, a cleanup budget of 5.5 s:**
  - **A `def` job sleeping 2 s:** `scheduler stopped` was logged at warning with `in_flight` 1, 0.503 s after shutdown began, and `TestClient` returned after 2.01 s.
  - **An `async def` job:** it was cancelled, and `TestClient` returned after 0.508 s.

**E6-13** `SchedulerSettings`.

- **Probe:**
  - `Mars/Olympus` failed with `1 validation error for SchedulerSettings` / `timezone` / `invalid timezone: Mars/Olympus [type=zoneinfo_str, …]`, and an empty value failed the same way.
- **Probe, `create_app`, in Task 1's tests run verbatim (E6-17):**
  - `SCHEDULER_TIMEZONE=Europe/Londn` made `create_app(settings)` raise `ValidationError` matching `timezone`.
  - `SCHEDULER_TIMEZONE=Europe/London` gave `app.state.scheduler.timezone == ZoneInfo("Europe/London")`.

**E6-14** Through the launcher, and Uvicorn's reloader.

- **Probe, `python -m app.launcher --reload`, then `SIGINT` to the process group:** the process exited 0 after 0.24 s, with this sequence:
  1. `Started reloader process`
  2. `Started server process`
  3. `Waiting for application startup.`
  4. `Scheduler started`
  5. `scheduler started` with `jobs` `[]`
  6. `Application startup complete.`
  7. `Shutting down`
  8. `Waiting for application shutdown.`
  9. `Paused scheduler job processing`
  10. `Scheduler has been shut down`
  11. `scheduler stopped`
  12. `Application shutdown complete.`
  13. `Finished server process`
  14. `Stopping reloader process`
- **Probe, without `--reload`, then `SIGTERM`:** the same lifespan sequence ended `scheduler stopped`, `Application shutdown complete.`, `Finished server process`.
- **Source,** Uvicorn 0.54.0 `supervisors/basereload.py`:
  - lines 86–97: `restart()` runs `self.process.terminate()` and then `self.process.join()`;
  - lines 102–107: `shutdown()` does the same.
  - Neither join has a timeout, so a reload, like Ctrl-C, waits for the worker's lifespan and for any thread that keeps the worker alive (E6-06).

**E6-15** The container.

- **Probe:** `docker run --rm python:3.15-slim-trixie python -c …` printed CPython 3.15.2, `True` for `/usr/share/zoneinfo`, and `Europe/London` for `zoneinfo.ZoneInfo('Europe/London')`. IANA zones therefore resolve in the image without the `tzdata` package from PyPI.
- **Probe:** a throwaway Compose project whose service printed `{"jobs": [], "event": "scheduler started"}` and then `not json` gave exactly those two lines from `docker compose logs --no-log-prefix app`. `down --volumes` removed its container and network.

**E6-16** Ruff and ty on the code as first planned. The changes made since, listed under E6-17's last probe, have not been probed.

- **Probe,** `ruff check` (default rules plus `I`) passed on the package and tests as first planned. That includes `add_job` with ten parameters, one of them named `id`, and a `with pytest.raises(...)` nested in `with TestClient(...)` that is followed by another statement.
- **Probe,** `ty check`:
  - `@asynccontextmanager` with `-> AsyncIterator[None]` gave `warning[deprecated]: The overload of 'asynccontextmanager' is deprecated … Use '-> AsyncGenerator[Foo]' instead.`
  - `@contextmanager` with `-> Iterator[None]` gave the matching warning.
  - With `AsyncGenerator[None]`, the package and tests as first planned gave "All checks passed!".

**E6-17** The tests fail when the behaviour they pin is missing.

- **Probe, without `scheduler.pause()` in the exit:** `test_no_run_starts_once_shutdown_begins` failed, with runs starting after shutdown began, and shutdown then waited until the work deadline. With `pause()`, it passed.
- **Probe, Task 2's state, an exit that shuts down without waiting, run before the changes listed under the next probe:** 19 tests passed and four failed:
  - the `def` in-flight test failed on the ERROR `Job "add_owner_slowly …" raised an exception` with `CancelledError`;
  - the `async def` in-flight test also failed;
  - both over-budget tests failed with `KeyError: 'in_flight'`.
- **Probe, the code as first planned:** the 20 test cases of Tasks 1–3 as first written, copied verbatim into the probe with its `wait_for` fixture, passed in 6.12 s. `ruff check` and `ty check` passed on them and on the package. The changes made since have not been probed: `SchedulerSettings` configured with only its `env_prefix`, `tests/conftest.py` without the `SchedulerSettings` import, the isolation block without the `model_config` patch, the deleted `.env` test (19 cases remain), and the over-budget test's whole-second timeout with its window of 1 to 2 s.
