import json
import logging
from pathlib import Path

from pydantic import ConfigDict
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.presets import Preset
from app.schemas.profile import DistanceFields, ProfileUpdate

logger = logging.getLogger(__name__)

# Git ignores this file, so a fresh clone does not have it.
STARTER_FILE = Path(__file__).resolve().parent / "starter_presets.json"


class StarterPreset(ProfileUpdate, DistanceFields):
    # A misspelled field name in the file stops init-db instead of being ignored.
    model_config = ConfigDict(extra="forbid")

    name: str


async def add_starter_presets(session: AsyncSession) -> None:
    """Adds the presets the database lacks. Existing ones keep the edits made in the app."""
    if not STARTER_FILE.exists():
        logger.warning("No starter presets added: %s does not exist", STARTER_FILE)
        return
    for starter in read_starter_presets():
        await session.execute(
            insert(Preset)
            .values(**starter.model_dump(mode="json"))
            .on_conflict_do_nothing(index_elements=[Preset.name])
        )
    await session.commit()


def read_starter_presets() -> list[StarterPreset]:
    entries = json.loads(STARTER_FILE.read_text(encoding="utf-8"))
    return [StarterPreset.model_validate(entry) for entry in entries]
