import pytest

from app import create_app
from app.config import TestConfig


@pytest.fixture()
def app(tmp_path):
    class Cfg(TestConfig):
        DATA_DIR = tmp_path
        MEDIA_DIR = tmp_path / "media"
        DATABASE_URL = f"sqlite:///{tmp_path / 'test.db'}"
        FRONTEND_DIST = tmp_path / "nodist"

    return create_app(Cfg)


@pytest.fixture()
def client(app):
    return app.test_client()
