# Changelog

## Unreleased

- Enforced a configurable request-body size limit for both declared and streamed HTTP bodies.
- Fixed report-list pagination so agency and classification filters apply before the result limit.
- Recorded report-list access events even when an agency has no visible reports.
- Added regression coverage for filtered pagination and oversized request handling.
- Extended CI to run Ruff linting, the test suite, and source/wheel builds.
- Configured explicit setuptools package discovery for the `src` layout.

## 1.0.0 - 2026-12-22

- Replaced the project initialization stub with a FastAPI reference service.
- Added agency API-key authentication and classification-based access control.
- Added explicit recipient-agency sharing scopes and purpose declarations.
- Added SQLite persistence and access audit events.
- Added request validation, health endpoint, API documentation, tests, and GitHub Actions CI.
- Documented production security and deployment limitations.
