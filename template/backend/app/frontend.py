from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response

RESERVED_PREFIXES: tuple[str, ...] = ("/api/",)


def not_reserved(request: Request) -> None:
    """Keep paths the API owns from falling back to the SPA entry HTML."""
    if request.url.path.startswith(RESERVED_PREFIXES):
        raise HTTPException(status_code=404)


def add_frontend(app: FastAPI, directory: Path) -> None:
    router = APIRouter(dependencies=[Depends(not_reserved)])
    router.frontend("/", directory=directory)
    app.include_router(router)

    @app.middleware("http")
    async def no_cache_entry_html(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Cache-Control"] = "no-cache"
        return response
