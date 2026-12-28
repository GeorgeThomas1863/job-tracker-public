from pydantic import Field

from app.schemas.common import MAX_INTEGER, Schema
from app.schemas.profile import ProfileFields, ProfileUpdate


class Preset(ProfileFields):
    id: int
    name: str


class PresetUpdate(ProfileUpdate):
    # The version of the editor's own profile that the edit started from.
    profile_version: int = Field(le=MAX_INTEGER)


class PresetChoice(Schema):
    preset_id: int = Field(le=MAX_INTEGER)
