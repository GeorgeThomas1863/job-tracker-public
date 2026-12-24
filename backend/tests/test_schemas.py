import pytest
from pydantic import ValidationError

from app.schemas.admin import CompanyPatch
from app.schemas.auth import SignupRequest
from app.schemas.jobs import CategoryPoints, JobPatch
from app.schemas.profile import ProfileFields, ProfileUpdate


def test_profile_confirmation_requires_a_real_search_term() -> None:
    with pytest.raises(ValidationError, match="target_titles or title_keywords"):
        ProfileUpdate(target_titles=[" "])
    assert ProfileUpdate(title_keywords=[" nurse "]).title_keywords == ["nurse"]
    assert ProfileFields().target_titles == []


@pytest.mark.parametrize("countries", [["us"], ["ZZ"], ["USA"]])
def test_profile_rejects_invalid_country_codes(countries: list[str]) -> None:
    with pytest.raises(ValidationError):
        ProfileFields(countries=countries)


@pytest.mark.parametrize(
    ("field", "too_many"),
    [("role_fit", 51), ("salary", 21), ("company", 11), ("location", 11), ("seniority", 11)],
)
def test_category_points_cannot_exceed_their_maximum(field: str, too_many: int) -> None:
    points = {"role_fit": 30, field: too_many}
    with pytest.raises(ValidationError):
        CategoryPoints(**points)


def test_unknown_score_categories_remain_null() -> None:
    assert CategoryPoints(role_fit=40).model_dump() == {
        "role_fit": 40,
        "salary": None,
        "company": None,
        "location": None,
        "seniority": None,
    }


def test_tracking_patch_distinguishes_omitted_fields_from_cleared_fields() -> None:
    assert JobPatch(status=None).model_dump(exclude_unset=True) == {"status": None}
    assert JobPatch(notes="").model_dump(exclude_unset=True) == {"notes": ""}
    with pytest.raises(ValidationError, match="notes cannot be null"):
        JobPatch(notes=None)


def test_company_patch_can_clear_host_but_cannot_clear_name() -> None:
    assert CompanyPatch(host=None).model_dump(exclude_unset=True) == {"host": None}
    with pytest.raises(ValidationError, match="name cannot be null"):
        CompanyPatch(name=None)


@pytest.mark.parametrize("username", ["ab", "a b", "a" * 31])
def test_signup_rejects_invalid_usernames(username: str) -> None:
    with pytest.raises(ValidationError):
        SignupRequest(email="user@example.com", username=username, password="1234567890")


def test_signup_rejects_short_passwords() -> None:
    with pytest.raises(ValidationError, match="password"):
        SignupRequest(email="user@example.com", username="valid-user", password="short")
