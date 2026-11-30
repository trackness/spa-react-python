import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select

from app.db import owned_session
from app.owners.models import Owner, Pet

TOM = {"kind": "cat", "name": "Tom", "lives": 9}
REX = {"kind": "dog", "name": "Rex"}


def test_created_owner_is_listed(client):
    created = client.post("/api/owners", json={"name": "Ada", "pets": [TOM, REX]})
    assert created.status_code == 201
    owner = created.json()
    assert (owner["name"], owner["pets"]) == ("Ada", [TOM, REX])
    assert client.get("/api/owners").json() == [owner]


def test_owner_without_pets_is_listed_in_creation_order(client):
    first = client.post("/api/owners", json={"name": "Ada", "pets": []})
    second = client.post("/api/owners", json={"name": "Bob", "pets": [REX]})
    assert first.json()["pets"] == []
    assert client.get("/api/owners").json() == [first.json(), second.json()]


def test_other_integrity_errors_are_not_reported_as_duplicates(app):
    factory = app.state.session_factory

    @event.listens_for(factory, "before_flush")
    def add_pet_without_owner(session, flush_context, instances):
        session.add(Pet(owner_id=999, kind="dog", name="Orphan"))

    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    finally:
        event.remove(factory, "before_flush", add_pet_without_owner)
    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    with owned_session(factory) as session:
        assert session.scalar(select(func.count()).select_from(Owner)) == 0
        assert session.scalar(select(func.count()).select_from(Pet)) == 0


@pytest.mark.parametrize(
    "pet", [Pet(kind="bird", name="Tweety"), Pet(kind="cat", name="Tom", lives=None)]
)
def test_a_stored_pet_that_is_not_a_valid_cat_or_dog_is_not_coerced(app, pet):
    with owned_session(app.state.session_factory) as session:
        session.add(Owner(name="Ada", pets=[pet]))
    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/api/owners").status_code == 500


def test_duplicate_name_is_a_409_and_keeps_nothing_from_that_request(app, client):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    response = client.post("/api/owners", json={"name": "Ada", "pets": [REX]})
    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    assert client.get("/api/owners").json()[0]["pets"] == [TOM]
    with owned_session(app.state.session_factory) as session:
        assert session.scalar(select(func.count()).select_from(Pet)) == 1


def test_invalid_cat_points_at_the_field_not_the_union_branch(client):
    response = client.post(
        "/api/owners",
        json={"name": "Ada", "pets": [{"kind": "cat", "name": "Tom", "lives": 10}]},
    )
    assert response.status_code == 422
    assert response.json()["errors"] == [
        {
            "detail": "Input should be less than or equal to 9",
            "pointer": "#/pets/0/lives",
            "location": "body",
        }
    ]


def test_requests_commit_or_roll_back_and_always_close_their_session(client, sessions):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    client.post("/api/owners", json={"name": "Ada", "pets": [REX]})
    assert sessions.outcomes == ["commit", "rollback"]
    assert len(sessions.begun) == 2
    assert all(
        any(session is closed for closed in sessions.closed)
        for session in sessions.begun
    )


def test_database_work_runs_off_the_event_loop(client, sessions):
    client.post("/api/owners", json={"name": "Ada", "pets": [TOM]})
    client.get("/api/owners")
    assert len(sessions.begun) == 2
    assert sessions.on_event_loop == 0
