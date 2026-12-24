import pytest

from app.matching.scoring import total_score


@pytest.mark.parametrize(
    ("points", "total"),
    [
        ((50, 20, 10, 10, 10), 100),
        ((40, None, None, None, None), 80),
        ((40, None, 5, 10, None), 79),
        ((0, None, None, None, None), 0),
        ((2, 0, 0, 0, None), 2),
        ((45, None, None, None, None), 90),
        ((1, 0, 0, None, None), 1),
    ],
)
def test_unknown_categories_are_left_out_and_the_rest_scaled(points, total: int) -> None:
    names = ("role_fit", "salary", "company", "location", "seniority")

    assert total_score(dict(zip(names, points, strict=True))) == total
