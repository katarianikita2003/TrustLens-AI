import os
import tempfile

# Configure an isolated, offline environment BEFORE the app is imported.
_tmp = tempfile.mkdtemp()
os.environ.update({
    "ENV": "test",
    "DATABASE_URL": f"sqlite:///{_tmp}/test.db",
    "GEMINI_API_KEY": "",
    "RATE_LIMIT_PER_MINUTE": "1000",
    "ADMIN_EMAIL": "reviewer@test.dev",
    "ADMIN_PASSWORD": "secret-pass",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def token(client):
    r = client.post("/api/auth/login", json={"email": "reviewer@test.dev", "password": "secret-pass"})
    assert r.status_code == 200
    return r.json()["access_token"]


@pytest.fixture
def auth(token):
    return {"Authorization": f"Bearer {token}"}
