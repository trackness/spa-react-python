---
paths:
  - "backend/**/*"
---

# Backend

- Request bodies that accept one of several shapes use a discriminated union (`Annotated[A | B, Field(discriminator="kind")]`), so validation errors point at the field and not at a union branch.
- Every route declares its error statuses with `error_responses(...)` from `app.problems`.
- Database-backed endpoints are plain `def` handlers that take `SessionDep`.
- The handler or service that writes owns the transaction with `with session.begin():`.
- A pure-read endpoint may take `ReadSessionDep` instead: it reads without waiting for or blocking a writer, and refuses writes.
- Use FastAPI `BackgroundTasks` only for short, best-effort work after a response.
- Each background task opens its own session in a transaction with `request.app.state.session_factory.begin()`, which commits, rolls back on error and closes; never hand the request's session to a task.
- Make outbound HTTP calls with the shared client from `HttpClientDep`, and never create a client per request.
- Keep httpx2's default timeouts unless a call needs others.
- After changing ORM models, run `uv run alembic revision --autogenerate -m "<change>"` in `backend/`, review the revision, and run `task check`; its `backend:migrations:check` fails on any model change no revision covers.
- `ON DELETE CASCADE` does nothing in a migration: a revision that deletes rows deletes the rows that refer to them too.
