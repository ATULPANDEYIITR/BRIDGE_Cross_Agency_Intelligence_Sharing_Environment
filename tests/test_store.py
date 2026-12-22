import sqlite3

import pytest

from bridge.store import Store


def report_payload():
    return {
        "title": "Synthetic report",
        "summary": "A synthetic report for transaction tests.",
        "category": "Test",
        "classification": "RESTRICTED",
        "allowed_agencies": ["agency-alpha"],
        "purpose": "Verify atomic report and audit persistence",
    }


def test_report_and_creation_audit_are_committed_together(tmp_path):
    store = Store(str(tmp_path / "store.sqlite3"))

    record = store.create_report("report-atomic-1", report_payload(), "agency-alpha")

    assert store.get_report(record["id"]) is not None
    events = store.audit_events("agency-alpha")
    assert any(
        event["action"] == "report.create"
        and event["resource_id"] == record["id"]
        and event["outcome"] == "allowed"
        for event in events
    )


def test_report_insert_rolls_back_when_creation_audit_fails(tmp_path):
    store = Store(str(tmp_path / "store-rollback.sqlite3"))
    with store.session() as db:
        db.execute("""
            CREATE TRIGGER reject_report_create_audit
            BEFORE INSERT ON audit_events
            WHEN NEW.action = 'report.create'
            BEGIN
                SELECT RAISE(ABORT, 'synthetic audit failure');
            END;
        """)

    with pytest.raises(sqlite3.IntegrityError):
        store.create_report("report-atomic-2", report_payload(), "agency-alpha")

    assert store.get_report("report-atomic-2") is None
