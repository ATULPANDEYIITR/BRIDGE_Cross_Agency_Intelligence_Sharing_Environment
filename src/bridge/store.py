"""Small SQLite persistence layer with parameterized SQL."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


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
            """)

    def create_report(self, report_id: str, payload: dict[str, Any], source_agency: str) -> dict[str, Any]:
        created_at = datetime.now(timezone.utc).isoformat()
        values = {**payload, "id": report_id, "source_agency": source_agency,
                  "allowed_agencies": json.dumps(payload["allowed_agencies"]), "created_at": created_at}
        with self.session() as db:
            db.execute("""INSERT INTO reports
                (id,title,summary,category,classification,source_agency,allowed_agencies,purpose,created_at)
                VALUES (:id,:title,:summary,:category,:classification,:source_agency,:allowed_agencies,:purpose,:created_at)""", values)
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

    def list_reports(self, limit: int) -> list[dict[str, Any]]:
        with self.session() as db:
            rows = db.execute("SELECT * FROM reports ORDER BY created_at DESC, id LIMIT ?", (limit,)).fetchall()
        return [self._decode_report(row) for row in rows]

    def audit(self, agency_id: str, action: str, resource_id: str | None, outcome: str) -> None:
        with self.session() as db:
            db.execute("INSERT INTO audit_events (occurred_at,agency_id,action,resource_id,outcome) VALUES (?,?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(), agency_id, action, resource_id, outcome))

    def audit_events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self.session() as db:
            rows = db.execute("SELECT occurred_at,agency_id,action,resource_id,outcome FROM audit_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(row) for row in rows]
