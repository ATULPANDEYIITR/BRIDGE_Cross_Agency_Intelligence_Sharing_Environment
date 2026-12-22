"""Small SQLite persistence layer with parameterized SQL."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_CLEARANCE_RANK = {"RESTRICTED": 1, "CONFIDENTIAL": 2, "SECRET": 3}


class Store:
    def __init__(self, database_path: str):
        self.database_path = database_path
        if database_path != ":memory:":
            Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        if self.database_path != ":memory:":
            connection.execute("PRAGMA journal_mode = WAL")
        return connection

    @contextmanager
    def session(self):
        db = self.connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self) -> None:
        with self.session() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    category TEXT NOT NULL,
                    classification TEXT NOT NULL CHECK(classification IN ('RESTRICTED','CONFIDENTIAL','SECRET')),
                    source_agency TEXT NOT NULL,
                    allowed_agencies TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    agency_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    resource_id TEXT,
                    outcome TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at);
                CREATE INDEX IF NOT EXISTS idx_audit_resource ON audit_events(resource_id);
                CREATE INDEX IF NOT EXISTS idx_audit_agency_id ON audit_events(agency_id, id DESC);
            """)

    def ping(self) -> None:
        """Raise a SQLite error when the persistence layer is unavailable."""
        with self.session() as db:
            db.execute("SELECT 1").fetchone()

    def create_report(self, report_id: str, payload: dict[str, Any], source_agency: str) -> dict[str, Any]:
        """Persist the report and its successful creation audit event atomically."""
        created_at = datetime.now(timezone.utc).isoformat()
        values = {
            **payload,
            "id": report_id,
            "source_agency": source_agency,
            "allowed_agencies": json.dumps(payload["allowed_agencies"]),
            "created_at": created_at,
        }
        with self.session() as db:
            db.execute(
                """INSERT INTO reports
                (id,title,summary,category,classification,source_agency,allowed_agencies,purpose,created_at)
                VALUES (
                    :id, :title, :summary, :category, :classification,
                    :source_agency, :allowed_agencies, :purpose, :created_at
                )""",
                values,
            )
            self._insert_audit(db, source_agency, "report.create", report_id, "allowed")
        return self._decode_report(values)

    @staticmethod
    def _decode_report(row: Any) -> dict[str, Any]:
        result = dict(row)
        result["allowed_agencies"] = json.loads(result["allowed_agencies"])
        return result

    def get_report(self, report_id: str) -> dict[str, Any] | None:
        with self.session() as db:
            row = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return self._decode_report(row) if row else None

    def list_reports(self, limit: int, agency_id: str, clearance: str) -> list[dict[str, Any]]:
        """Return only records visible to an agency before applying the page limit."""
        clearance_rank = _CLEARANCE_RANK.get(clearance, 0)
        with self.session() as db:
            rows = db.execute("""
                SELECT report.*
                FROM reports AS report
                WHERE EXISTS (
                    SELECT 1
                    FROM json_each(report.allowed_agencies) AS recipient
                    WHERE recipient.value = ?
                )
                AND CASE report.classification
                    WHEN 'RESTRICTED' THEN 1
                    WHEN 'CONFIDENTIAL' THEN 2
                    WHEN 'SECRET' THEN 3
                    ELSE 99
                END <= ?
                ORDER BY report.created_at DESC, report.id
                LIMIT ?
            """, (agency_id, clearance_rank, limit)).fetchall()
        return [self._decode_report(row) for row in rows]

    @staticmethod
    def _insert_audit(
        db: sqlite3.Connection,
        agency_id: str,
        action: str,
        resource_id: str | None,
        outcome: str,
    ) -> None:
        db.execute(
            "INSERT INTO audit_events (occurred_at,agency_id,action,resource_id,outcome) VALUES (?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(), agency_id, action, resource_id, outcome),
        )

    def audit(self, agency_id: str, action: str, resource_id: str | None, outcome: str) -> None:
        with self.session() as db:
            self._insert_audit(db, agency_id, action, resource_id, outcome)

    def audit_events(self, agency_id: str, limit: int = 100) -> list[dict[str, Any]]:
        """Return audit events belonging only to the requesting agency."""
        with self.session() as db:
            rows = db.execute(
                """SELECT occurred_at,agency_id,action,resource_id,outcome
                FROM audit_events WHERE agency_id = ? ORDER BY id DESC LIMIT ?""",
                (agency_id, limit),
            ).fetchall()
        return [dict(row) for row in rows]
