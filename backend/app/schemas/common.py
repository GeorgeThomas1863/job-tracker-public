from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, field_validator

PAGE_SIZE = 50
# The largest number the database's integer columns hold.
MAX_INTEGER = 2**31 - 1
CountInt = Annotated[int, Field(ge=0, le=MAX_INTEGER)]
RecordId = Annotated[int, Path(le=MAX_INTEGER)]
PageNumber = Annotated[int, Field(ge=1, le=100_000)]


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    # PostgreSQL text cannot hold a NUL character.
    @field_validator("*")
    @classmethod
    def reject_nul(cls, value: object) -> object:
        for item in value if isinstance(value, list) else [value]:
            if isinstance(item, str) and "\x00" in item:
                raise ValueError("Text cannot contain NUL characters")
        return value


def require_values(patch: BaseModel, *fields: str) -> None:
    """For patch fields that may be left out but not cleared."""
    for field in fields:
        if field in patch.model_fields_set and getattr(patch, field) is None:
            raise ValueError(f"{field} cannot be null")


class Page[Item](Schema):
    items: list[Item]
    total: int
    page: int
    page_size: int = PAGE_SIZE


class Queued(Schema):
    queued: int
