from fastapi import APIRouter

from app.main import create_app
from app.settings import Settings


def operations(schema):
    return [
        (path, method, operation)
        for path, item in schema["paths"].items()
        for method, operation in item.items()
    ]


def test_every_documented_error_is_problem_details(app):
    schema = app.openapi()
    for _, _, operation in operations(schema):
        responses = operation["responses"]
        assert "500" in responses
        if "parameters" in operation or "requestBody" in operation:
            assert "422" in responses
        for status, response in responses.items():
            if int(status) >= 400:
                name = "ValidationProblem" if status == "422" else "Problem"
                assert response["content"] == {
                    "application/problem+json": {
                        "schema": {"$ref": f"#/components/schemas/{name}"}
                    }
                }
    components = schema["components"]["schemas"]
    assert {"Problem", "ValidationProblem", "FieldError"} <= components.keys()
    assert "HTTPValidationError" not in components


def test_operation_ids_are_unique_function_names_and_every_operation_is_tagged(app):
    ids = [operation["operationId"] for _, _, operation in operations(app.openapi())]
    assert len(ids) == len(set(ids))
    assert "healthz" in ids
    assert all(operation.get("tags") for _, _, operation in operations(app.openapi()))


def test_schema_follows_routes_added_after_the_first_call(app):
    app.openapi()
    router = APIRouter(tags=["late"])

    @router.get("/late")
    def late() -> None: ...

    app.include_router(router)
    schema = app.openapi()
    assert "/late" in schema["paths"]
    assert {"Problem", "ValidationProblem", "FieldError"} <= schema["components"][
        "schemas"
    ].keys()


def test_schema_does_not_depend_on_settings(app, tmp_path):
    other = Settings(database_path=tmp_path / "other.db", port=9999, log_level="DEBUG")
    assert create_app(other).openapi() == app.openapi()
