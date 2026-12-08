import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.db.session import get_db
from backend.app.main import app
from backend.app.models.user import User
from backend.app.core.security import hash_password, create_access_token

TEST_DATABASE_NAME = "loan_assistant_test"

test_database_url = URL.create(
    drivername="postgresql+psycopg",
    username=settings.postgres_user,
    password=settings.postgres_password,
    host="localhost",
    port=5432,
    database=TEST_DATABASE_NAME,
)

test_engine = create_engine(
    test_database_url,
    pool_pre_ping=True,
)


@pytest.fixture
def db_connection():
    if test_engine.url.database != TEST_DATABASE_NAME:
        raise RuntimeError(
            "Integration tests must use loan_assistant_test."
        )

    connection = test_engine.connect()
    transaction = connection.begin()

    try:
        yield connection
    finally:
        if transaction.is_active:
            transaction.rollback()

        connection.close()


@pytest.fixture
def db_session(db_connection):
    TestingSessionLocal = sessionmaker(
        bind=db_connection,
        autoflush=False,
        autocommit=False,
        join_transaction_mode="create_savepoint",
    )

    with TestingSessionLocal() as session:
        yield session


@pytest.fixture
def client(db_session):
    original_overrides = app.dependency_overrides.copy()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)

@pytest.fixture
def admin_headers(db_session):
    admin = User(
        email="test_admin@example.com",
        full_name="Test Admin",
        password_hash=hash_password("TestAdmin@123"),
        role="admin",
        is_active=True,
    )

    db_session.add(admin)
    db_session.flush()

    token = create_access_token(admin.id)

    return {
        "Authorization": f"Bearer {token}"
    }

@pytest.fixture
def reviewer_headers(db_session):
    reviewer = User(
        email="test_reviewer@example.com",
        full_name="Test Reviewer",
        password_hash=hash_password("TestReviewer@123"),
        role="reviewer",
        is_active=True,
    )

    db_session.add(reviewer)
    db_session.flush()

    token = create_access_token(reviewer.id)

    return {
        "Authorization": f"Bearer {token}"
    }