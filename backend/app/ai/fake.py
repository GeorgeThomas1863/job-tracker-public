from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal

from pydantic import BaseModel

from app.enums import AiPurpose

# An empty draft would leave the form unfilled in demos and browser tests.
DEFAULT_ANSWERS = {
    AiPurpose.profile_draft: {
        "target_titles": ["Project Manager"],
        "title_keywords": ["project", "program"],
        "skills": ["Planning", "Budgeting"],
        "preferred_industries": [],
        "seniority_levels": ["mid"],
        "years_experience": 5,
        "summary": "Sample summary from fake AI mode.",
        "home_location": None,
    }
}

_answers: ContextVar[dict[AiPurpose, object]] = ContextVar("fake_answers", default=DEFAULT_ANSWERS)
_cost: ContextVar[Decimal] = ContextVar("fake_cost", default=Decimal(0))


@contextmanager
def fake_answers(
    answers: dict[AiPurpose, object] | None = None, *, cost: str = "0"
) -> Iterator[None]:
    answer_token = _answers.set(DEFAULT_ANSWERS | (answers or {}))
    cost_token = _cost.set(Decimal(cost))
    try:
        yield
    finally:
        _answers.reset(answer_token)
        _cost.reset(cost_token)


def make_answer[OutputModel: BaseModel](
    purpose: AiPurpose, output_type: type[OutputModel]
) -> OutputModel:
    if purpose in _answers.get():
        return output_type.model_validate(_answers.get()[purpose])
    schema = output_type.model_json_schema()
    return output_type.model_validate(_schema_value(schema, schema))


def fake_cost() -> Decimal:
    return _cost.get()


def _schema_value(schema: dict, root: dict) -> object:
    if "$ref" in schema:
        return _schema_value(root["$defs"][schema["$ref"].split("/")[-1]], root)
    for key in ("default", "const"):
        if key in schema:
            return schema[key]
    if "enum" in schema:
        return schema["enum"][0]
    for key in ("anyOf", "oneOf"):
        if key in schema:
            return _schema_value(schema[key][0], root)
    kind = schema.get("type", "object")
    if kind == "object":
        return {
            name: _schema_value(schema["properties"][name], root)
            for name in schema.get("required", [])
        }
    if kind == "array":
        return [_schema_value(schema["items"], root) for _ in range(schema.get("minItems", 0))]
    if kind in ("number", "integer"):
        return _number_value(schema)
    if kind == "boolean":
        return False
    if kind == "null":
        return None
    return "x" * max(1, schema.get("minLength", 1))


def _number_value(schema: dict) -> int | float:
    # The highest allowed score lets fake matches show up in the job list.
    if "maximum" in schema:
        return schema["maximum"]
    return max(schema.get("minimum", 0), schema.get("exclusiveMinimum", -1) + 1)
