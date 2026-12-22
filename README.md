# BRIDGE: Cross-Agency Intelligence Sharing Environment

BRIDGE is a Python reference API for controlled information exchange between separately administered agencies. It demonstrates agency authentication, explicit recipient scopes, classification clearance, purpose declaration, access auditing, and bounded request handling. The repository uses synthetic training records only.

> **Safety and deployment boundary:** This is a development reference implementation, not a certified government or law-enforcement information system. Do not store classified, personal, operational, or otherwise sensitive real-world information in it. Production use requires an approved security architecture, independent assessment, federated identity, managed secrets, encryption, retention controls, and an operational authorization process.

## Features

- Agency-specific API-key authentication with constant-time key comparison.
- Classification levels: `RESTRICTED`, `CONFIDENTIAL`, and `SECRET`.
- Explicit list of agencies permitted to receive each report.
- Purpose declaration on every report.
- Access checks on report listing and retrieval.
- Agency-scoped audit events for allowed and denied actions, including empty report-list requests.
- Atomic persistence of each new report and its successful creation audit event.
- SQLite persistence with parameterized SQL.
- List filtering by recipient agency and clearance before pagination.
- Request-body size enforcement for declared and streamed HTTP bodies.
- Validated API models and rejection of unknown request fields.
- Separate liveness (`/health`) and database-readiness (`/ready`) endpoints.

## Requirements

- Python 3.11 or newer.
- pip.

## Setup

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
Copy-Item .env.example .env
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
cp .env.example .env
```

Edit `.env` and replace the example agency keys with unique random values of at least 24 characters. The example values are not production credentials. Set environment variables in the shell or use a local dotenv loader of your choice; the application intentionally does not load `.env` files automatically.

Example PowerShell configuration:

```powershell
$env:BRIDGE_DATABASE_PATH = ".\data\bridge.sqlite3"
$env:BRIDGE_MAX_REQUEST_BYTES = "32768"
$env:BRIDGE_AGENCY_CREDENTIALS = '{"agency-alpha":{"key":"replace-with-a-unique-random-key-123456","clearance":"SECRET"},"agency-beta":{"key":"replace-with-another-random-key-123456","clearance":"CONFIDENTIAL"}}'
```

## Run

```bash
python main.py
```

The API listens on `http://127.0.0.1:8000`. Interactive API documentation is available at `/docs`. `/health` checks process liveness, while `/ready` checks that the configured SQLite database can be queried.

## API usage

All `/api/v1` endpoints require `X-Agency-ID` and `X-Agency-Key` headers. Example using PowerShell:

```powershell
$headers = @{
  "X-Agency-ID" = "agency-alpha"
  "X-Agency-Key" = $env:BRIDGE_ALPHA_KEY
}
$body = @{
  title = "Synthetic incident pattern"
  summary = "A fictional training record for testing controlled information exchange."
  category = "Incident Pattern"
  classification = "CONFIDENTIAL"
  allowed_agencies = @("agency-alpha", "agency-beta")
  purpose = "Cross-agency incident correlation exercise"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/v1/reports" -Headers $headers -ContentType "application/json" -Body $body
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/reports" -Headers $headers
```

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Public liveness check that does not depend on the database |
| GET | `/ready` | Public readiness check; returns `503` when the database is unavailable |
| POST | `/api/v1/reports` | Create a report for an explicit set of agencies |
| GET | `/api/v1/reports` | List reports visible to the authenticated agency |
| GET | `/api/v1/reports/{report_id}` | Retrieve one report if scope and clearance allow |
| GET | `/api/v1/audit` | Read the authenticated agency's audit events; requires `SECRET` clearance |

A report is visible only when the requesting agency is listed in `allowed_agencies` and its clearance is at least the report classification. Visibility is applied before the list limit, so inaccessible newer records cannot displace older visible records. A denied or unknown report read returns `404` to reduce resource-existence disclosure. Audit reads require `SECRET` clearance and return only events belonging to the authenticated agency; clearance does not grant visibility into another agency's audit trail. A report and its successful creation audit event are committed in one database transaction.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `BRIDGE_DATABASE_PATH` | `./data/bridge.sqlite3` | SQLite database file path |
| `BRIDGE_MAX_REQUEST_BYTES` | `32768` | Maximum HTTP request-body size, from 1 KiB to 10 MiB |
| `BRIDGE_AGENCY_CREDENTIALS` | Empty | JSON object mapping agency IDs to `{ "key", "clearance" }` |

The service validates the credential JSON at startup. Agency identifiers must contain 1-80 letters, digits, dots, underscores, colons, or hyphens. Up to 100 agencies are accepted; each credential object must contain exactly `key` and `clearance`. Keys must be at least 24 characters and must not have surrounding whitespace. Clearances must be `RESTRICTED`, `CONFIDENTIAL`, or `SECRET`. The credential JSON is limited to 64 KiB. Configure credentials through a secrets manager in production. Never commit `.env` or real credentials. Request bodies exceeding the configured size limit receive `413`; the middleware checks both the declared content length and actual streamed bytes.

## Architecture

- `main.py`: Uvicorn entry point.
- `src/bridge/api.py`: FastAPI routes, liveness/readiness checks, and application factory.
- `src/bridge/config.py`: strict environment configuration and agency-credential validation.
- `src/bridge/middleware.py`: bounded HTTP request-body handling.
- `src/bridge/security.py`: agency authentication and classification policy.
- `src/bridge/schemas.py`: request and response validation.
- `src/bridge/store.py`: SQLite persistence, policy-filtered report listing, atomic report/audit writes, and agency-scoped audit reads.
- `tests/`: API and policy regression tests.

## Tests and quality checks

Run the same checks used by GitHub Actions:

```bash
python -m ruff check .
pip-audit
bandit -r src --severity-level medium --confidence-level medium
python -m pytest
python -m build
```

The test suite covers liveness and database readiness, report creation, atomic creation auditing, authorized and unauthorized access, agency-scoped audit visibility, classification enforcement, missing and malformed credentials, request validation, sharing-scope validation, filtered pagination, bounded request bodies, and bounded list limits. GitHub Actions also audits installed dependencies for known published vulnerabilities, scans application source with Bandit, starts Uvicorn, checks `/health` and `/ready` over HTTP, and builds the source and wheel distributions on each supported Python version.

## Deployment guidance

For a production deployment, use a managed ASGI runtime behind a TLS-terminating reverse proxy or gateway. Replace the demonstration agency-key mechanism with approved federated identity and short-lived signed tokens. Use managed PostgreSQL, encrypted backups, key rotation, centralized audit storage with tamper-evidence, rate limiting, network segmentation, monitoring, retention/deletion controls, disaster recovery, and an independent threat model and security assessment. Configure least-privilege service accounts and restrict `/docs` where operational policy requires it.

No cloud deployment is configured by this repository. No paid services or external infrastructure are provisioned by default.

## Troubleshooting

- **401 Unauthorized:** Check that both agency headers are present and match an agency in `BRIDGE_AGENCY_CREDENTIALS`.
- **403 Forbidden on creation:** The source agency must be included in `allowed_agencies`, and its clearance must meet the requested classification.
- **404 on report retrieval:** The report may not exist, may not be shared with the agency, or may exceed its clearance.
- **413 Request Entity Too Large:** Increase `BRIDGE_MAX_REQUEST_BYTES` within the documented 1 KiB to 10 MiB range, or reduce the request body.
- **422 Unprocessable Entity:** Check required fields, length limits, classification values, duplicate agency IDs, and unknown fields.
- **503 Database unavailable:** Check the configured SQLite path and directory permissions; `/ready` verifies database access.
- **Database cannot be opened:** Confirm the process can write to the parent directory configured by `BRIDGE_DATABASE_PATH`.
- **No credentials configured:** Set `BRIDGE_AGENCY_CREDENTIALS` before using `/api/v1` endpoints.

## License

No license has been added. Existing repository licensing status is unchanged; obtain the appropriate authorization before redistributing this project.
