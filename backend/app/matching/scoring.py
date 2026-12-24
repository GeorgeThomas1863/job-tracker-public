from typing import Any

from pydantic import BaseModel, Field

MAX_POINTS = {"role_fit": 50, "salary": 20, "company": 10, "location": 10, "seniority": 10}
QUICK_PASS_SCORE = 40
MAX_SCORE = 100


def points_field(category: str, **options: Any) -> Any:
    return Field(ge=0, le=MAX_POINTS[category], **options)


def category_points(answer: BaseModel) -> dict[str, int | None]:
    return {category: getattr(answer, category) for category in MAX_POINTS}


def total_score(points: dict[str, int | None]) -> int:
    earned = 0
    possible = 0
    for category, value in points.items():
        if value is not None:
            earned += value
            possible += MAX_POINTS[category]
    # Halves round up. round() would send some of them down.
    return (2 * MAX_SCORE * earned + possible) // (2 * possible)
