from fastapi import APIRouter

from app.main import create_app
from app.problems import error_responses
from app.settings import Settings

items = APIRouter(tags=["items"])


@items.get("/items/{item_id}", responses=error_responses(422))
def read_item(item_id: int) -> None: ...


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
    assert app.openapi()["paths"]["/healthz"]["get"]["operationId"] == "healthz"


def test_owners_operations_are_named_after_their_functions(app):
    by_id = {
        operation["operationId"]: operation
        for _, _, operation in operations(app.openapi())
    }
    assert {"create_owner", "list_owners"} <= by_id.keys()
    assert {"201", "409", "422", "500"} == by_id["create_owner"]["responses"].keys()


def test_routes_with_input_document_validation_problems(app):
    app.include_router(items)
    schema = app.openapi()
    assert schema["paths"]["/items/{item_id}"]["get"]["responses"]["422"][
        "content"
    ] == {
        "application/problem+json": {
            "schema": {"$ref": "#/components/schemas/ValidationProblem"}
        }
    }
    assert "HTTPValidationError" not in schema["components"]["schemas"]


def test_unregistered_status_is_documented_with_its_class_name():
    assert error_responses(499)[499]["description"] == "Client Error"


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


def test_the_schema_is_served_under_the_api_prefix_only(client):
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    assert {"/healthz", "/api/owners"} <= response.json()["paths"].keys()
    assert client.get("/openapi.json").status_code == 404


def test_schema_does_not_depend_on_settings(app, tmp_path):
    other = Settings(database_path=tmp_path / "other.db", port=9999, log_level="DEBUG")
    other_app = create_app(other)
    try:
        assert other_app.openapi() == app.openapi()
    finally:
        other_app.state.engine.dispose()
        other_app.state.read_engine.dispose()
