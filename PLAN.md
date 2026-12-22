# BRIDGE implementation plan

## Purpose

BRIDGE is a reference environment for controlled intelligence sharing between separately administered agencies. The initial delivery focuses on a small, testable API with explicit agency identity, classification checks, sharing scopes, purpose declarations, and access auditing. It uses synthetic data only.

## Definition of done

- [x] Replace the initialization stub with a runnable API.
- [x] Validate request fields and reject unknown input fields.
- [x] Authenticate agency requests using configurable per-agency credentials.
- [x] Enforce both classification clearance and explicit agency sharing scope.
- [x] Record successful and denied resource access in an audit table.
- [x] Persist records using parameterized SQLite queries.
- [x] Add automated tests for expected and denied flows.
- [x] Filter visible reports before applying list pagination limits.
- [x] Enforce a configurable upper bound on streamed and declared request bodies.
- [x] Document setup, API use, configuration, architecture, and limitations.
- [x] Add CI for supported Python versions.
- [x] Add linting, automated tests, a live Uvicorn health check, and source/wheel build checks to CI.
- [x] Verify the expanded GitHub Actions workflow after push on a clean GitHub Actions checkout (Python 3.11, 3.12, and 3.13).
- [ ] Complete a separate local fresh-clone verification; local DNS resolution to github.com is unavailable in this execution environment.
- [ ] Integrate production identity, key management, database, monitoring, and independent security review before real-world deployment.

## Prioritized milestones

1. **Core API and policy enforcement:** agency authentication, report lifecycle, clearance and sharing-scope checks.
2. **Governance and traceability:** audit events for allowed and denied actions, including empty list requests; explicit purpose declarations.
3. **Quality controls:** schema validation, automated tests, request size limits, dependency bounds, linting, packaging, and CI.
4. **Operational readiness:** deployment guidance, health endpoint, database persistence, and explicit production hardening requirements.

## Decisions

- Python 3.11+ with FastAPI and Pydantic 2.
- SQLite for a zero-cost local reference deployment; production deployments should use managed PostgreSQL with encrypted storage and backups.
- Agency API keys are a development authentication mechanism, not a substitute for production federated identity or hardware-backed key management.
- Access denial returns 404 for report reads to reduce resource-existence disclosure.
- Report-list recipient and clearance filtering happens in SQLite before the requested page limit is applied.
- Request bodies are bounded by `BRIDGE_MAX_REQUEST_BYTES`, defaulting to 32 KiB and capped at 10 MiB.
- Synthetic data only. No real personal, operational, classified, or law-enforcement data should be entered into this reference build.
