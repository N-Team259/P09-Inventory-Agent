# P09 QA Test Plan

## Document status

This plan describes the real QA suite in `test/` and the actual P09 repository structure.

## Scope

| Area | Source | Coverage |
|---|---|---|
| Smart tools | `tools/smart_tools.py` | Valid, invalid, missing, and edge-case inputs for all five functions |
| Real tool integration | `tools/smart_tools.py` | A non-monkeypatched integration test that calls `_tables()` against the repository's actual data setup |
| API | `api/app/main.py` and `api/app/routers/` | Health, auth, items, search, operations, approvals/RBAC, reports, and chat |
| Data isolation | `data/inventory.db` | Copied into pytest temporary storage with `shutil.copy2`; tests do not modify the original database |
| NFR-01 | Smart tools and API | Clear validation and error behavior |
| NFR-02 | `api/app/auth.py` and approval/item routers | Role restrictions and approval separation |
| NFR-03 | `api/app/agent/loop.py` | Empty-message clarification and honest missing-LLM behavior |
| NFR-04 | `test/test_nfr_performance.py` | 20 consecutive tool calls; optional psutil and CodeCarbon checks |
| NFR-05 | Test evidence | Exact pytest output and source/reproduction links |

## Test strategy

### Isolated smart-tool unit tests

`test/test_inventory_tools.py` uses temporary JSON files or in-memory fixtures for the five
smart-tool functions. It covers valid inputs, invalid inputs, missing values, sorting,
expiry warnings, anomalies, and storage selection.

The isolated tests do not use or modify `data/inventory.db`.

### Real smart-tool integration test

`test/test_inventory_tools.py` includes a separate test that does not monkeypatch
`smart_tools._tables`. It calls the real implementation against the repository's actual
tool data setup, exposing whether `tools/inventory_data.json` exists or is missing.

### Real API integration tests

`test/test_api_endpoints.py` does not create or replace database tables. It copies the
actual `data/inventory.db` into a pytest temporary directory with `shutil.copy2`, and
redirects `api.app.db._connect` only to that temporary copy. The tests use the real
FastAPI app and the real SQLite schema and seed data.

Covered endpoints include `/`, `/health`, `/auth/login`, `/items`, item search,
`/operations`, `/approvals`, `/reports`, and `/chat`.

The search test for `GET /items?q=laptop` and item creation test are intentionally real
and remain visible if the repository schema and route implementation disagree.

### Performance and resource checks

`test/test_nfr_performance.py` executes 20 consecutive calls to
`contextual_forecast` and compares the maximum measured call time with the README example
guard of less than 3.0 seconds. This is a README example, not an officially approved
project target.

psutil and CodeCarbon checks are optional. Missing packages or configuration produce a
clear skipped result and are never converted into fabricated RAM or SCI values.

## Entry criteria

- Repository source and `data/inventory.db` are present.
- Python 3 and pytest are available.
- FastAPI and test dependencies are installed.

## Exit criteria

- `docs/test_report.md` contains the exact latest `python3 -m pytest test -q` output.
- Real failures, skips, and warnings remain visible.
- Reproduced application defects are listed in `docs/defect_log.md`.
- No file in `api/`, `tools/`, or `data/` is modified by QA testing.

## Defect handling

A defect is documented only when it is confirmed by actual source inspection and by a
real failing test or reproducible behavior.
