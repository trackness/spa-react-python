from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

RESERVED_PREFIXES: tuple[str, ...] = ("/api/",)


def not_reserved(request: Request) -> None:
    """Keep paths the API owns from falling back to the SPA entry HTML."""
    if request.url.path.startswith(RESERVED_PREFIXES):
        raise HTTPException(status_code=404)


class NoCacheEntryHtml:
    """Pure ASGI, so fields bound in an async route survive to the server's access line."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_no_cache(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", [])
                headers = MutableHeaders(scope=message)
                if headers.get("content-type", "").startswith("text/html"):
                    headers["Cache-Control"] = "no-cache"
            await send(message)

        await self.app(scope, receive, send_with_no_cache)


def add_frontend(app: FastAPI, directory: Path) -> None:
    router = APIRouter(dependencies=[Depends(not_reserved)])
    router.frontend("/", directory=directory)
    app.include_router(router)

    app.add_middleware(NoCacheEntryHtml)
