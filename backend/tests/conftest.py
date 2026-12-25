"""Shared test setup: a fresh SQLite file for every test."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "projectos-test.db"
    monkeypatch.setenv("PROJECTOS_DB", str(path))
    return path


@pytest.fixture()
def client(db_path: Path) -> TestClient:
    # Import after the env var is set so startup uses the temp database.
    from app.db import init_db
    from app.main import app

    init_db()
    with TestClient(app) as test_client:
        yield test_client
