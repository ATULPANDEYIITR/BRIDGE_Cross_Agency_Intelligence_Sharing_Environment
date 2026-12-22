from tests.conftest import headers, credentials as fixture_credentials


def payload(**overrides):
    value = {
        "title": "Coordinated incident pattern",
        "summary": "Synthetic training record describing a fictional incident pattern.",
        "category": "Incident Pattern",
        "classification": "CONFIDENTIAL",
        "allowed_agencies": ["agency-alpha", "agency-beta"],
        "purpose": "Cross-agency incident correlation exercise",
    }
    value.update(overrides)
    return value


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_checks_database(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_returns_503_when_database_is_unavailable(client, monkeypatch):
    import sqlite3

    def fail_ping():
        raise sqlite3.OperationalError("synthetic database outage")

    monkeypatch.setattr(client.app.state.store, "ping", fail_ping)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "Database unavailable"


def test_create_and_read_authorized_report(client):
    created = client.post("/api/v1/reports", json=payload(), headers=headers())
    assert created.status_code == 201
    report_id = created.json()["id"]
    read = client.get(f"/api/v1/reports/{report_id}", headers=headers("agency-beta"))
    assert read.status_code == 200
    assert read.json()["source_agency"] == "agency-alpha"


def test_successful_report_creation_is_audited(client):
    created = client.post("/api/v1/reports", json=payload(), headers=headers())
    assert created.status_code == 201
    events = client.app.state.store.audit_events("agency-alpha")
    assert any(
        event["action"] == "report.create"
        and event["resource_id"] == created.json()["id"]
        and event["outcome"] == "allowed"
        for event in events
    )


def test_unauthorized_agency_cannot_read_report(client):
    created = client.post("/api/v1/reports", json=payload(), headers=headers())
    report_id = created.json()["id"]
    response = client.get(f"/api/v1/reports/{report_id}", headers=headers("agency-gamma"))
    assert response.status_code == 404


def test_clearance_is_enforced(client):
    body = payload(classification="SECRET", allowed_agencies=["agency-alpha", "agency-beta"])
    created = client.post("/api/v1/reports", json=body, headers=headers())
    assert created.status_code == 201
    response = client.get(f"/api/v1/reports/{created.json()['id']}", headers=headers("agency-beta"))
    assert response.status_code == 404


def test_invalid_credentials_are_rejected(client):
    response = client.get("/api/v1/reports", headers={"X-Agency-ID": "agency-alpha", "X-Agency-Key": "wrong"})
    assert response.status_code == 401


def test_missing_credentials_are_rejected(client):
    assert client.get("/api/v1/reports").status_code == 401


def test_unknown_fields_are_rejected(client):
    response = client.post("/api/v1/reports", json=payload(unapproved_field="no"), headers=headers())
    assert response.status_code == 422


def test_source_must_be_in_sharing_scope(client):
    response = client.post("/api/v1/reports", json=payload(allowed_agencies=["agency-beta"]), headers=headers())
    assert response.status_code == 403


def test_audit_access_requires_secret_clearance(client):
    assert client.get("/api/v1/audit", headers=headers("agency-beta")).status_code == 403
    assert client.get("/api/v1/audit", headers=headers("agency-alpha")).status_code == 200


def test_audit_endpoint_only_returns_requesting_agency_events(tmp_path):
    from fastapi.testclient import TestClient

    from bridge.api import create_app
    from bridge.config import AgencyCredential, Settings

    credentials = {
        "agency-alpha": AgencyCredential("alpha-isolated-audit-key-012345", "SECRET"),
        "agency-beta": AgencyCredential("beta-isolated-audit-key-0123456", "SECRET"),
    }
    app = create_app(Settings(str(tmp_path / "audit-isolation.sqlite3"), credentials))
    client = TestClient(app)
    app.state.store.audit("agency-beta", "report.read", "synthetic-beta-id", "allowed")
    app.state.store.audit("agency-alpha", "report.read", "synthetic-alpha-id", "allowed")

    response = client.get(
        "/api/v1/audit",
        headers={
            "X-Agency-ID": "agency-alpha",
            "X-Agency-Key": "alpha-isolated-audit-key-012345",
        },
    )
    assert response.status_code == 200
    assert response.json()
    assert all(event["agency_id"] == "agency-alpha" for event in response.json())
    assert not any(event["resource_id"] == "synthetic-beta-id" for event in response.json())


def test_list_only_returns_records_within_scope_and_clearance(client):
    client.post("/api/v1/reports", json=payload(), headers=headers())
    client.post(
        "/api/v1/reports",
        json=payload(title="Restricted training note", classification="RESTRICTED"),
        headers=headers(),
    )
    response = client.get("/api/v1/reports", headers=headers("agency-gamma"))
    assert response.status_code == 200
    assert response.json() == []


def test_list_filters_before_applying_page_limit(client):
    shared = client.post("/api/v1/reports", json=payload(), headers=headers())
    private = client.post(
        "/api/v1/reports",
        json=payload(title="Private agency note", allowed_agencies=["agency-alpha"]),
        headers=headers(),
    )
    assert shared.status_code == private.status_code == 201

    response = client.get("/api/v1/reports?limit=1", headers=headers("agency-beta"))
    assert response.status_code == 200
    assert [record["id"] for record in response.json()] == [shared.json()["id"]]


def test_report_list_attempt_is_audited_even_when_no_records_are_visible(client):
    response = client.get("/api/v1/reports", headers=headers("agency-gamma"))
    assert response.status_code == 200
    assert response.json() == []

    events = client.app.state.store.audit_events("agency-gamma")
    assert any(event["action"] == "report.list" for event in events)


def test_oversized_request_is_rejected(tmp_path, credentials):
    from fastapi.testclient import TestClient

    from bridge.api import create_app
    from bridge.config import Settings

    settings = Settings(str(tmp_path / "limited.sqlite3"), credentials, max_request_bytes=128)
    limited_client = TestClient(create_app(settings))
    response = limited_client.post(
        "/api/v1/reports",
        json=payload(summary="x" * 500),
        headers=headers(),
    )
    assert response.status_code == 413


def test_validation_rejects_duplicate_agencies(client):
    response = client.post(
        "/api/v1/reports",
        json=payload(allowed_agencies=["agency-alpha", "agency-alpha"]),
        headers=headers(),
    )
    assert response.status_code == 422


def test_validation_rejects_invalid_agency_identifiers(client):
    response = client.post(
        "/api/v1/reports",
        json=payload(allowed_agencies=["agency alpha"]),
        headers=headers(),
    )
    assert response.status_code == 422


def test_limit_is_bounded(client):
    assert client.get("/api/v1/reports?limit=1000", headers=headers()).status_code == 422
