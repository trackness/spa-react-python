import logging
from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Any, Literal

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.routing import iter_route_contexts
from fastapi.utils import is_body_allowed_for_status_code
from pydantic import BaseModel, TypeAdapter
from pydantic.json_schema import models_json_schema
from starlette.exceptions import HTTPException
from starlette.routing import Match

PROBLEM_MEDIA_TYPE = "application/problem+json"
_DEFS = "#/$defs/"
# RFC 9110 section 15 names each status class; an unregistered code takes its class name.
_STATUS_CLASSES = {
    1: "Informational",
    2: "Successful",
    3: "Redirection",
    4: "Client Error",
    5: "Server Error",
}


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None


class FieldError(BaseModel):
    detail: str
    pointer: str
    location: Literal["body", "query", "path", "header", "cookie"]


class ValidationProblem(Problem):
    errors: list[FieldError]


def problem(
    status: int, detail: str | None = None, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    title = (
        HTTPStatus(status).phrase
        if status in HTTPStatus
        else _STATUS_CLASSES[status // 100]
    )
    body = Problem(title=title, status=status, detail=detail)
    return JSONResponse(
        body.model_dump(exclude_none=True),
        status_code=status,
        headers=headers,
        media_type=PROBLEM_MEDIA_TYPE,
    )


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {
        status: {
            "description": HTTPStatus(status).phrase,
            "content": {
                PROBLEM_MEDIA_TYPE: {
                    "schema": {
                        "$ref": "#/components/schemas/"
                        + ("ValidationProblem" if status == 422 else "Problem")
                    }
                }
            },
        }
        for status in statuses
    }


def _json_pointer(root: dict[str, Any], path: Sequence[int | str]) -> str:
    # Walk the schema alongside `loc` so discriminator tags never reach the pointer.
    def resolve(node: dict[str, Any]) -> dict[str, Any]:
        ref = node.get("$ref", "")
        return root["$defs"][ref.removeprefix(_DEFS)] if ref.startswith(_DEFS) else node

    node, tokens = resolve(root), []
    for element in path:
        match node.get("anyOf"):
            case [schema, {"type": "null"}] | [{"type": "null"}, schema]:
                node = resolve(schema)
        mapping = node.get("discriminator", {}).get("mapping", {})
        if element in mapping:
            node = resolve({"$ref": mapping[element]})
            continue
        tokens.append(str(element).replace("~", "~0").replace("/", "~1"))
        child = (
            node.get("items", {})
            if isinstance(element, int)
            else node.get("properties", {}).get(element, {})
        )
        node = resolve(child)
    return "#" + "".join(f"/{token}" for token in tokens)


def _field_error(error: Mapping[str, Any], body_schema: dict[str, Any]) -> FieldError:
    location, *path = error["loc"]
    if error["type"] == "json_invalid":
        pointer = "#"
    else:
        pointer = _json_pointer(body_schema if location == "body" else {}, path)
    return FieldError(detail=error["msg"], pointer=pointer, location=location)


async def _validation_problem(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    body_schema: dict[str, Any] = {}
    if any(error["loc"][0] == "body" for error in errors):
        annotation = request.scope["route"].body_field.field_info.annotation
        body_schema = TypeAdapter(annotation).json_schema()
    body = ValidationProblem(
        title=HTTPStatus(422).phrase,
        status=422,
        detail="Request validation failed.",
        errors=[_field_error(error, body_schema) for error in errors],
    )
    return JSONResponse(
        body.model_dump(exclude_none=True),
        status_code=422,
        media_type=PROBLEM_MEDIA_TYPE,
    )


async def _http_problem(request: Request, exc: HTTPException) -> Response:
    if not is_body_allowed_for_status_code(exc.status_code):
        return Response(status_code=exc.status_code, headers=exc.headers)
    detail = (
        exc.detail if isinstance(exc.detail, str) and exc.status_code < 500 else None
    )
    headers = dict(exc.headers or {})
    if exc.status_code == 405:
        if "Allow" in headers:
            # Starlette's Allow lists only the first matching route's methods.
            methods = {
                method
                for route in iter_route_contexts(request.app.routes)
                if route.matches(dict(request.scope))[0] != Match.NONE
                for method in route.methods or ()
            }
            headers["Allow"] = ", ".join(sorted(methods))
        else:
            headers["Allow"] = "GET, HEAD"
    return problem(exc.status_code, detail, headers)


async def _unexpected_problem(request: Request, exc: Exception) -> JSONResponse:
    structlog.get_logger(__name__).error("unhandled exception", exc_info=exc)
    # Exceptions cannot be weakly referenced, so the mark is an attribute.
    exc.problem_logged = True  # ty: ignore[missing-attribute]
    return problem(500)


def _skip_logged_exception(record: logging.LogRecord) -> bool:
    # Starlette re-raises after the 500 handler, and Uvicorn would log the traceback again.
    return not (
        record.exc_info and getattr(record.exc_info[1], "problem_logged", False)
    )


def add_problem_details(app: FastAPI) -> None:
    app.exception_handler(RequestValidationError)(_validation_problem)
    app.exception_handler(HTTPException)(_http_problem)
    app.exception_handler(Exception)(_unexpected_problem)
    logging.getLogger("uvicorn.error").addFilter(_skip_logged_exception)
    build_openapi = app.openapi
    problems = models_json_schema(
        [(Problem, "serialization"), (ValidationProblem, "serialization")],
        ref_template="#/components/schemas/{model}",
    )[1]["$defs"]

    def openapi() -> dict[str, Any]:
        # FastAPI caches the schema and rebuilds it when routes change; the merge is idempotent.
        schema = build_openapi()
        schema.setdefault("components", {}).setdefault("schemas", {}).update(problems)
        return schema

    app.openapi = openapi
