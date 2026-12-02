import os

os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only-0123456789abcdef")

import pytest

from app import app, limiter


@pytest.fixture(autouse=True)
def reset_limiter():
    limiter.reset()
    yield


@pytest.fixture
def client():
    return app.test_client()
