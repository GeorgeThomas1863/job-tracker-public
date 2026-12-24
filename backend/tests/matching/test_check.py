from sqlalchemy import func, select

from app.ai.fake import fake_answers
from app.matching.check import check_ai
from app.models import AiUsage, User


async def test_check_ai_prints_a_grade_and_cost_and_leaves_no_rows(db_session, capsys) -> None:
    with fake_answers(cost="0.012"):
        await check_ai()

    printed = capsys.readouterr().out
    assert "Score: 100 of 100" in printed
    assert "Cost: $0.012000" in printed
    for model in (User, AiUsage):
        assert await db_session.scalar(select(func.count()).select_from(model)) == 0
