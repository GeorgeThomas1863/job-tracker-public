from collections.abc import Callable

import pytest


@pytest.fixture
async def admin(api_client, make_user: Callable, login_as: Callable):
    await login_as(await make_user(is_admin=True))
    return api_client
