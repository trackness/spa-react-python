from typing import Annotated, Literal

from pydantic import BaseModel, Field


class Cat(BaseModel):
    kind: Literal["cat"]
    name: str
    lives: Annotated[int, Field(ge=1, le=9)]


class Dog(BaseModel):
    kind: Literal["dog"]
    name: str


AnyPet = Annotated[Cat | Dog, Field(discriminator="kind")]


class OwnerCreate(BaseModel):
    name: str
    pets: list[AnyPet]


class Owner(BaseModel):
    id: int
    name: str
    pets: list[AnyPet]
