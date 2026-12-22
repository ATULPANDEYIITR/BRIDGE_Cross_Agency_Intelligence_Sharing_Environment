from tests.conftest import headers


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


def test_create_and_read_authorized_report(client):
    created = client.post("/api/v1/reports", json=payload(), headers=headers())
    assert created.status_code == 201
    report_id = created.json()["id"]
    read = client.get(f"/api/v1/reports/{report_id}", headers=headers("agency-beta"))
    assert read.status_code == 200
    assert read.json()["source_agency"] == "agency-alpha"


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


def test_list_only_returns_records_within_scope_and_clearance(client):
    client.post("/api/v1/reports", json=payload(), headers=headers())
    client.post("/api/v1/reports", json=payload(title="Restricted training note", classification="RESTRICTED"), headers=headers())
    response = client.get("/api/v1/reports", headers=headers("agency-gamma"))
    assert response.status_code == 200
    assert response.json() == []


def test_validation_rejects_duplicate_agencies(client):
    response = client.post("/api/v1/reports", json=payload(allowed_agencies=["agency-alpha", "agency-alpha"]), headers=headers())
    assert response.status_code == 422


def test_limit_is_bounded(client):
    assert client.get("/api/v1/reports?limit=1000", headers=headers()).status_code == 422
