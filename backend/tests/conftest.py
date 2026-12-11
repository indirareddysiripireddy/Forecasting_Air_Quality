import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.session import build_engine, get_session
from app.main import create_app

TEST_SECRET = "isolated-test-secret-for-aerosense-0123456789-abcdef"


@pytest.fixture
def settings():
    return Settings(
        _env_file=None,
        app_env="test",
        jwt_signing_secret=TEST_SECRET,
        database_url="postgresql+psycopg://nobody:unused@127.0.0.1:1/unavailable",
        db_connect_timeout=1,
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        yield client


@pytest.fixture(scope="session")
def pg_settings():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is required for PostgreSQL integration tests")
    parsed = make_url(url)
    if not parsed.database or not parsed.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL database name must end in _test")
    return Settings(
        _env_file=None, app_env="test", database_url=url, jwt_signing_secret=TEST_SECRET
    )


@pytest.fixture(scope="session")
def migrated_engine(pg_settings):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    prior = {
        name: os.environ.get(name) for name in ("DATABASE_URL", "JWT_SIGNING_SECRET", "APP_ENV")
    }
    os.environ.update(
        DATABASE_URL=pg_settings.database_url.get_secret_value(),
        JWT_SIGNING_SECRET=TEST_SECRET,
        APP_ENV="test",
    )
    try:
        command.upgrade(config, "head")
        command.check(config)
    finally:
        for name, value in prior.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    engine = build_engine(pg_settings)
    yield engine
    engine.dispose()


@pytest.fixture
def db(migrated_engine):
    # Outer transaction isolates ALL synthetic fixtures, including service commits.
    with migrated_engine.connect() as connection:
        outer = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as session:
            yield session
        outer.rollback()


@pytest.fixture
def pg_client(db, pg_settings):
    app = create_app(pg_settings)

    def isolated_session():
        # Release fixture setup's savepoint, retaining it inside the outer test
        # transaction. A failed request can then roll back only its own work.
        db.commit()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.rollback()

    app.dependency_overrides[get_session] = isolated_session
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
