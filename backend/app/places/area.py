from dataclasses import dataclass

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.enums import DescriptionState
from app.models import Company, Job, JobPlace, Profile, ZipCode
from app.scrapers.locations import VAGUE_LOCATION

EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class SearchArea:
    latitude: float
    longitude: float
    radius_miles: int
    include_remote: bool


async def find_search_area(session: AsyncSession, profile: Profile) -> SearchArea | None:
    if not profile.zip_code or profile.remote_only:
        return None
    position = await session.get(ZipCode, profile.zip_code)
    if position is None:
        raise ValueError(f"No US zip code {profile.zip_code}")
    return SearchArea(
        position.latitude, position.longitude, profile.radius_miles, profile.include_remote
    )


def is_in_area(area: SearchArea) -> ColumnElement:
    has_places = select(JobPlace.id).where(JobPlace.job_id == Job.id).correlate(Job).exists()
    nearby = (
        select(JobPlace.id)
        .where(
            JobPlace.job_id == Job.id,
            _miles(area, JobPlace.latitude, JobPlace.longitude) <= area.radius_miles,
        )
        .correlate(Job)
        .exists()
    )
    home_nearby = (
        select(ZipCode.code)
        .where(
            ZipCode.code == Company.home_zip,
            _miles(area, ZipCode.latitude, ZipCode.longitude) <= area.radius_miles,
        )
        .correlate(Company)
        .exists()
    )
    unread_vague = and_(
        Job.description_state == DescriptionState.pending,
        or_(
            Job.location.is_(None),
            Job.location == "",
            Job.location.regexp_match(VAGUE_LOCATION, "i"),
        ),
    )
    return or_(
        and_(Job.is_remote.is_(True), area.include_remote),
        nearby,
        # A remote job that names no town is not at the company's home.
        and_(Job.is_remote.is_not(True), ~has_places, home_nearby),
        unread_vague,
    )


def nearest_miles(area: SearchArea) -> ColumnElement:
    nearest = (
        select(func.min(_miles(area, JobPlace.latitude, JobPlace.longitude)))
        .where(JobPlace.job_id == Job.id)
        .correlate(Job)
        .scalar_subquery()
    )
    home = (
        select(_miles(area, ZipCode.latitude, ZipCode.longitude))
        .where(ZipCode.code == Company.home_zip)
        .correlate(Company)
        .scalar_subquery()
    )
    # A remote job is not done at the company's home.
    return func.coalesce(nearest, case((Job.is_remote.is_not(True), home)))


async def require_known_zip(session: AsyncSession, zip_code: str) -> None:
    if await session.get(ZipCode, zip_code) is None:
        raise ValueError(f"No US zip code {zip_code}")


def _miles(area: SearchArea, latitude, longitude) -> ColumnElement:
    half_latitude = func.radians(latitude - area.latitude) / 2
    half_longitude = func.radians(longitude - area.longitude) / 2
    haversine = func.pow(func.sin(half_latitude), 2) + func.cos(
        func.radians(area.latitude)
    ) * func.cos(func.radians(latitude)) * func.pow(func.sin(half_longitude), 2)
    return (
        2
        * EARTH_RADIUS_MILES
        * func.asin(func.sqrt(func.least(1.0, func.greatest(0.0, haversine))))
    )
