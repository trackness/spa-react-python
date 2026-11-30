from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db import owned_session
from app.owners.models import Owner

router = APIRouter()


def add_owner(factory: sessionmaker[Session], name: str) -> None:
    with owned_session(factory) as session:
        session.add(Owner(name=name))


@router.post("/test/background-owner", status_code=202)
def schedule_owner(request: Request, background: BackgroundTasks) -> None:
    background.add_task(add_owner, request.app.state.session_factory, "Grace")


def test_background_task_writes_through_its_own_session(app, sessions):
    app.include_router(router)
    with TestClient(app) as client:
        assert client.post("/test/background-owner").status_code == 202
    assert sessions.outcomes == ["commit"]
    assert any(session is sessions.begun[0] for session in sessions.closed)
    with owned_session(app.state.session_factory) as session:
        assert session.scalars(select(Owner.name)).all() == ["Grace"]
