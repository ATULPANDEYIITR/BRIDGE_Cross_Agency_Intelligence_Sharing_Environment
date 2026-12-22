from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bridge.api import create_app
from bridge.config import AgencyCredential, Settings


@pytest.fixture
def credentials():
    return {
        "agency-alpha": AgencyCredential("alpha-test-key-012345678901", "SECRET"),
        "agency-beta": AgencyCredential("beta-test-key-0123456789012", "CONFIDENTIAL"),
        "agency-gamma": AgencyCredential("gamma-test-key-01234567890", "RESTRICTED"),
    }


@pytest.fixture
def client(tmp_path: Path, credentials):
    settings = Settings(str(tmp_path / "bridge-test.sqlite3"), credentials)
    return TestClient(create_app(settings))


def headers(agency="agency-alpha"):
    keys = {
        "agency-alpha": "alpha-test-key-012345678901",
        "agency-beta": "beta-test-key-0123456789012",
        "agency-gamma": "gamma-test-key-01234567890",
    }
    return {"X-Agency-ID": agency, "X-Agency-Key": keys[agency]}


@pytest.fixture
def auth_headers():
    return headers
