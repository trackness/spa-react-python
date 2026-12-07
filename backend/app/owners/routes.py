import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import ReadSessionDep, SessionDep
from app.owners import schemas
from app.owners.models import Owner, Pet
from app.problems import error_responses

router = APIRouter(prefix="/api/owners", tags=["owners"])


def to_pet(pet: schemas.Cat | schemas.Dog) -> Pet:
    lives = pet.lives if isinstance(pet, schemas.Cat) else None
    return Pet(kind=pet.kind, name=pet.name, lives=lives)


pet_adapter = TypeAdapter(schemas.AnyPet)


def from_pet(kind: str, name: str, lives: int | None) -> schemas.Cat | schemas.Dog:
    # Validating through the union rejects an unknown kind or a cat without lives.
    return pet_adapter.validate_python({"kind": kind, "name": name, "lives": lives})


@router.post("", status_code=201, responses=error_responses(422, 409))
def create_owner(body: schemas.OwnerCreate, session: SessionDep) -> schemas.Owner:
    owner = Owner(name=body.name, pets=[to_pet(pet) for pet in body.pets])
    try:
        with session.begin():
            session.add(owner)
    except IntegrityError as error:
        if (
            isinstance(error.orig, sqlite3.IntegrityError)
            and error.orig.sqlite_errorname == "SQLITE_CONSTRAINT_UNIQUE"
        ):
            raise HTTPException(
                409, "An owner with this name already exists."
            ) from error
        raise
    return schemas.Owner(
        id=owner.id,
        name=owner.name,
        pets=[from_pet(pet.kind, pet.name, pet.lives) for pet in owner.pets],
    )


@router.get("")
def list_owners(session: ReadSessionDep) -> list[schemas.Owner]:
    rows = session.execute(
        select(Owner.id, Owner.name, Pet.kind, Pet.name.label("pet_name"), Pet.lives)
        .outerjoin(Pet)
        .order_by(Owner.id, Pet.id)
    )
    owners: dict[int, schemas.Owner] = {}
    for owner_id, name, kind, pet_name, lives in rows:
        owner = owners.setdefault(
            owner_id, schemas.Owner(id=owner_id, name=name, pets=[])
        )
        if kind is not None:
            owner.pets.append(from_pet(kind, pet_name, lives))
    return list(owners.values())
