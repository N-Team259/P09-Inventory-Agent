# P09 QA Test Execution Report

## Execution status

The latest run exposed four reproducible defects and remains red.

## Command

```text
python3 -m pytest test -q
```

## Exact pytest output

```text
....FF...F.........................F..s                                  [100%]
=================================== FAILURES ===================================
________________ test_real_items_search_exposes_column_mismatch ________________

client = <starlette.testclient.TestClient object at 0x7d766769d6d0>

    def test_real_items_search_exposes_column_mismatch(client):
        response = client.get("/items?q=laptop")
>       assert response.status_code == 200
E       assert 503 == 200
E        +  where 503 = <Response [503 Service Unavailable]>.status_code

test/test_api_endpoints.py:88: AssertionError
________________ test_real_create_item_exposes_schema_mismatch _________________

client = <starlette.testclient.TestClient object at 0x7d766769f080>

    def test_real_create_item_exposes_schema_mismatch(client):
        response = client.post(
            "/items",
            headers={"X-Role": "RECEIVING_CLERK"},
            json={"name": "QA Added Item", "unit": "piece"},
        )
>       assert response.status_code == 201
E       assert 400 == 201
E        +  where 400 = <Response [400 Bad Request]>.status_code

test/test_api_endpoints.py:99: AssertionError
_______________ test_real_rejection_does_not_record_review_note ________________

client = <starlette.testclient.TestClient object at 0x7d766769e510>

    def test_real_rejection_does_not_record_review_note(client):
        response = client.post(
            "/approvals/1/reject",
            headers={"X-Role": "SUPERVISOR"},
            json={"reviewer_user_id": 4, "reason": "Quantity mismatch"},
        )
        assert response.status_code == 200
        assert response.json()["status"] == "REJECTED"
>       assert response.json()["review_note"] == "Quantity mismatch"
E       AssertionError: assert None == 'Quantity mismatch'

test/test_api_endpoints.py:159: AssertionError
_________________ test_real_repository_smart_tool_data_source __________________

    def test_real_repository_smart_tool_data_source():
        result = smart_tools.smart_balancing({"Engineering": 10, "medical": 30})
>       assert result["status"] == "success"
E       AssertionError: assert 'error' == 'success'
E
E       - success
E       + error

test/test_inventory_tools.py:215: AssertionError
=============================== warnings summary ===============================
../../../.local/lib/python3.12/site-packages/fastapi/testclient.py:1
  /home/sajad/.local/lib/python3.12/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ============================
FAILED test/test_api_endpoints.py::test_real_items_search_exposes_column_mismatch
FAILED test/test_api_endpoints.py::test_real_create_item_exposes_schema_mismatch
FAILED test/test_api_endpoints.py::test_real_rejection_does_not_record_review_note
FAILED test/test_inventory_tools.py::test_real_repository_smart_tool_data_source
4 failed, 34 passed, 1 skipped, 1 warning in 0.99s
```

## Test summary

- **Passed:** 34
- **Failed:** 4
- **Skipped:** 1
- **Warnings:** 1

## NFR status

| Item | Status |
|---|---|
| NFR-01 validation | Reproduced validation/schema defects; exact pytest result recorded above |
| NFR-02 role separation | RBAC denials passed; approval record logging defect reproduced |
| NFR-03 agent reliability | Empty-request clarification and missing-LLM behavior tested |
| NFR-04 official latency target | Pending - configuration not yet provided |
| NFR-04 README example guard | 20 tool calls are covered in `test/test_nfr_performance.py`; guard is `< 3.0s` and explicitly not formally approved |
| RAM | Pending - configuration not yet provided |
| CodeCarbon | Pending - package/configuration not yet provided |
| SCI | Pending - configuration not yet provided |
| NFR-05 evidence | Mapped to real source files and exact pytest output |
