import os
import tempfile
from collections.abc import Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Ensure test environment does not touch production DB or call real Gemini
_temp_db = os.path.join(tempfile.gettempdir(), "finequs_test_unused.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_temp_db}"
os.environ["APP_PIN"] = "1234"
os.environ["SESSION_SECRET"] = "test-session-secret-key"
os.environ["AI_MODE"] = "gemini"
os.environ["GEMINI_API_KEY"] = "test-dummy-key"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from seed import seed_database  # noqa: E402


@pytest.fixture()
def db_engine(tmp_path):
    db_file = tmp_path / "test_finequs.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_engine) -> Generator[TestClient, None, None]:
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    # Seed the isolated test database
    with TestingSessionLocal() as s:
        seed_database(s)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_and_get_csrf(client: TestClient, pin: str = "1234") -> str:
    res = client.post("/auth/login", json={"pin": pin})
    assert res.status_code == 200
    data = res.json()
    return data["csrf_token"]
