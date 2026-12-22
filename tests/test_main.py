def test_project_entry_point_exposes_fastapi_application(monkeypatch, tmp_path):
    monkeypatch.setenv("BRIDGE_DATABASE_PATH", str(tmp_path / "entrypoint.sqlite3"))
    monkeypatch.delenv("BRIDGE_AGENCY_CREDENTIALS", raising=False)

    from main import app

    assert app.title == "BRIDGE Cross-Agency Intelligence Sharing Environment"
