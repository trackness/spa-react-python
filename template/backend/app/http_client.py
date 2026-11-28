from typing import Annotated

import httpx2
import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.problems import problem

logger = structlog.get_logger(__name__)


def get_http_client(request: Request) -> httpx2.AsyncClient:
    return request.app.state.http_client


HttpClientDep = Annotated[httpx2.AsyncClient, Depends(get_http_client)]


def add_outbound_error_handlers(app: FastAPI) -> None:
    """Map an unhandled outbound failure to 504 (timeout) or 502, with no upstream details.

    Starlette picks the most specific class along the exception's MRO, so a timeout is never a 502.
    """

    @app.exception_handler(httpx2.TimeoutException)
    async def timeout_handler(
        request: Request, exc: httpx2.TimeoutException
    ) -> JSONResponse:
        logger.error("outbound request failed", exc_info=exc)
        return problem(504)

    @app.exception_handler(httpx2.HTTPError)
    async def http_error_handler(
        request: Request, exc: httpx2.HTTPError
    ) -> JSONResponse:
        logger.error("outbound request failed", exc_info=exc)
        return problem(502)
