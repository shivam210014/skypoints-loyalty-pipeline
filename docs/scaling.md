# Running at billions of rows a day

The Python runner is for local demos and tests. Production runs in Snowflake with the
SQL in `sql/snowflake/`, which is entirely set-based.

| Concern | Approach |
|---|---|
| **Ingestion** | Source system writes files to cloud storage. Snowpipe (auto-ingest) or a scheduled `COPY INTO` loads them; COPY runs in parallel across files and skips files already loaded. Large files are split into 100–250 MB chunks for parallelism. |
| **Header-driven parsing** | Lines land whole in `RAW_MEMBER_LINE`; `ARRAY_POSITION` over the file's `|H|` record maps fields by name in one set-based pass. |
| **Orchestration** | `airflow/dags/skypoints_daily.py` runs `09` → `14` per business date (`{{ ds }}`), one day at a time, with retries, a must-pass data-quality gate and failure alerts. Snowpipe loads files as they land; the DAG transforms each completed day. |
| **Incremental processing** | Every step filters on `BUSINESS_DATE`. In production, streams on `RAW_MEMBER` / `RAW_REDEMPTION` plus tasks chain 10 → 11 → 12 → 13 → 14 so only new rows are processed. |
| **Latest record wins** | `QUALIFY ROW_NUMBER()` dedupes the batch, then one `MERGE` updates MEMBER_CURRENT. Only members touched today are re-routed, not the whole table. |
| **Pruning** | `MEMBER_CURRENT` and country tables are clustered by `COUNTRY_CODE`; `REDEMPTION_FLAT` by `TXN_DATE`. |
| **Idempotency** | Staging and quarantine delete the day before inserting; redemptions `MERGE` on `TXN_ID`; routing runs in one transaction. Re-running a day gives the same result. |
| **Compute** | Separate warehouses for loading and for querying, so heavy loads do not slow analysts. |
| **Many countries** | Country tables are listed in config. With dozens of countries, one clustered `MEMBER_CURRENT` plus a secure view per country avoids copying data. |
| **Monitoring** | `14_dq_checks.sql` runs after each load; a non-zero result fails the task and alerts. |
