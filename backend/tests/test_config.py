import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from brf.api.main import app
from brf.config import get_settings


def test_reads_database_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@host:5432/name")

    assert get_settings().database_url == "postgresql://user:pass@host:5432/name"


def test_app_does_not_start_without_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # "with" is what makes TestClient run the app's startup code.
    with pytest.raises(ValidationError, match="database_url"):
        with TestClient(app):
            pass


def test_empty_database_url_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")

    with pytest.raises(ValidationError, match="database_url"):
        get_settings()
