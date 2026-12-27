# P09 Structured Defect Log

## Summary

Four defects were reproduced by the real pytest suite. These entries contain only
confirmed code/schema mismatches or missing repository data.

| Defect ID | Area | Source | Exact Reproduction | Severity | Status | Recommended Fix |
|---|---|---|---|---|---|---|
| DEF-001 | Smart-tool data integration | `tools/smart_tools.py:12,26` | Call `smart_tools.smart_balancing({"Engineering": 10, "medical": 30})` without monkeypatching `_tables`. The function returns `Data file not found: .../tools/inventory_data.json` rather than `status: success`. Reproduced by `test_real_repository_smart_tool_data_source`. | High | Confirmed | Add the required `tools/inventory_data.json` export or adapt `_tables`/`load_data` to use the real repository data source and keep the documented contract consistent. |
| DEF-002 | Item search endpoint | `api/app/routers/items.py:34-40` | `GET /items?q=laptop` against the copied real `data/inventory.db` returns HTTP 503. The route uses `lower(name)`, while the actual `items` table has `item_name`. Reproduced by `test_real_items_search_exposes_column_mismatch`. | High | Confirmed | Replace search SQL with `lower(item_name)` and align item response field names with the real SQLite schema. |
| DEF-003 | Item creation endpoint | `api/app/routers/items.py:62-76` | `POST /items` with `X-Role: RECEIVING_CLERK` and `{"name":"QA Added Item","unit":"piece"}` returns HTTP 400 against the real database. The route/schema use `name`, while the actual `items` table uses `item_name`. Reproduced by `test_real_create_item_exposes_schema_mismatch`. | High | Confirmed | Align `Item` schema, request validation, and insert/update column mapping with `item_name`, while preserving the real database column. |
| DEF-004 | Approval rejection audit record | `api/app/routers/approvals.py:35-48` | `POST /approvals/1/reject` with `X-Role: SUPERVISOR`, `reviewer_user_id: 4`, and `reason: "Quantity mismatch"` returns HTTP 200 and status `REJECTED`, but `review_note` is `null` instead of the rejection reason. The real `Action_drafts` table uses `review_note`; `_set_status` checks for `reason`. Reproduced by `test_real_rejection_does_not_record_review_note`. | Medium | Confirmed | Update `_set_status` to write the rejection reason to `review_note` for the real `Action_drafts` schema. |
