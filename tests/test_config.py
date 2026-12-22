import json

import pytest

from bridge.config import Settings


def clear_bridge_environment(monkeypatch):
    monkeypatch.delenv("BRIDGE_AGENCY_CREDENTIALS", raising=False)
    monkeypatch.delenv("BRIDGE_DATABASE_PATH", raising=False)
    monkeypatch.delenv("BRIDGE_MAX_REQUEST_BYTES", raising=False)


@pytest.mark.parametrize(
    "agency,credential",
    [
        ("agency alpha", {"key": "a-valid-test-secret-key-123456", "clearance": "SECRET"}),
        ("agency-alpha", {"key": "a-valid-test-secret-key-123456", "clearance": []}),
        ("agency-alpha", {"key": " a-valid-test-secret-key-123456 ", "clearance": "SECRET"}),
        ("agency-alpha", {"key": "a-valid-test-secret-key-123456", "clearance": "TOP_SECRET"}),
        ("agency-alpha", {"key": "a-valid-test-secret-key-123456", "clearance": "SECRET", "extra": "value"}),
    ],
)
def test_invalid_agency_credentials_fail_with_value_error(monkeypatch, agency, credential):
    clear_bridge_environment(monkeypatch)
    monkeypatch.setenv("BRIDGE_AGENCY_CREDENTIALS", json.dumps({agency: credential}))
    with pytest.raises(ValueError):
        Settings.from_env()


def test_invalid_database_path_fails_fast(monkeypatch):
    clear_bridge_environment(monkeypatch)
    monkeypatch.setenv("BRIDGE_DATABASE_PATH", "   ")
    with pytest.raises(ValueError, match="BRIDGE_DATABASE_PATH"):
        Settings.from_env()


def test_invalid_request_size_fails_fast(monkeypatch):
    clear_bridge_environment(monkeypatch)
    monkeypatch.setenv("BRIDGE_MAX_REQUEST_BYTES", "not-an-integer")
    with pytest.raises(ValueError, match="BRIDGE_MAX_REQUEST_BYTES"):
        Settings.from_env()


def test_valid_environment_settings_are_loaded(monkeypatch):
    clear_bridge_environment(monkeypatch)
    monkeypatch.setenv(
        "BRIDGE_AGENCY_CREDENTIALS",
        json.dumps({
            "agency-alpha": {
                "key": "valid-test-agency-alpha-secret-123",
                "clearance": "SECRET",
            }
        }),
    )
    monkeypatch.setenv("BRIDGE_DATABASE_PATH", "./test-data/bridge.sqlite3")
    monkeypatch.setenv("BRIDGE_MAX_REQUEST_BYTES", "4096")

    settings = Settings.from_env()

    assert settings.database_path == "./test-data/bridge.sqlite3"
    assert settings.max_request_bytes == 4096
    assert settings.agency_credentials["agency-alpha"].clearance == "SECRET"
