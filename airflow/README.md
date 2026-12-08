# Airflow orchestration

`dags/skypoints_daily.py` runs the Snowflake SQL in `../sql/snowflake/` once per
business date.

```
copy_raw ─► wait_for_members ─────┐
         └► wait_for_redemptions ─┤
                                  ▼
load_staging ─► validate ─► route_members ─► redemptions ─► dq_gate ─► dq_report
   (10)           (11)          (12)            (13)                     (14)
```

| Task | What it does | Fails when |
|---|---|---|
| `copy_raw` | `09_copy_raw.sql`: loads new files from the stages (a catch-up if Snowpipe already did) | Snowflake error |
| `wait_for_members`, `wait_for_redemptions` | Wait until the day's rows are in the raw tables; checks every 10 min | Nothing arrived after 6 hours |
| `load_staging` … `redemptions` | One task per SQL file, 10 → 13, each for yesterday then today | Snowflake error |
| `dq_gate` | Must-pass checks: no duplicate members, one country per member, country tables add up, raw = staging for both dates | Any check is false |
| `dq_report` | Runs `14_dq_checks.sql`; quarantine reasons and reports go to the task log | Snowflake error |

## How the date is passed

The SQL files start with a hand-set date so they can be run in a Snowflake worksheet:

```sql
SET BUSINESS_DATE = '2024-01-15';
```

`dags/skypoints_sql.py` replaces that line with `SET BUSINESS_DATE = '{{ ds }}';`, and
Airflow renders `{{ ds }}` per run. With a daily schedule, `{{ ds }}` is the start of the
data interval: the run starting at 02:00 on 16 Jan processes the files for 15 Jan.

## 1-day lookback: late batches

Each transformation task (`10`–`13`) runs its SQL twice, in the same task: first for the
previous business date (`ds - 1`), then for the run date (`ds`).

```
run for 16 Jan:  SET BUSINESS_DATE = '2024-01-15'; ...steps...   ← picks up late 15 Jan batches
                 SET BUSINESS_DATE = '2024-01-16'; ...steps...
```

So a batch for 15 Jan that lands after the 15 Jan run is processed by the 16 Jan run,
with no manual rerun. Yesterday is processed first, so its changes are settled before
today's are applied. The gate checks both dates; the sensors wait only for today's files.
`LOOKBACK_DAYS` in `dags/skypoints_sql.py` sets the window (each extra day costs one more
pass over that day's data). Batches later than the window still need a backfill.

## Safe to retry and backfill

- `max_active_runs=1` and `depends_on_past=True`: one day at a time, in order, and a day
  only runs after the previous one succeeded.
- Every step is idempotent: staging and quarantine delete the day before inserting,
  the MERGE only applies newer records, routing runs in one transaction, and COPY skips
  files it has loaded.
- Reprocess a range: `airflow dags backfill -s 2024-01-15 -e 2024-01-20 skypoints_daily`

## Setup

1. `pip install -r requirements.txt` in the Airflow environment.
2. Create a Snowflake connection `snowflake_skypoints` (account, user, role, warehouse,
   database `SKYPOINTS`), e.g. under Admin → Connections.
3. Run the setup files `01`–`06` once in Snowflake.
4. Copy `dags/` to the Airflow DAGs folder and set `SKYPOINTS_SQL_DIR` to where
   `sql/snowflake/` is deployed.
5. Replace the placeholder alert address in `default_args`.

## Where Snowpipe fits

In production, Snowpipe (`AUTO_INGEST`) loads each file within about a minute of it
landing in S3, and this DAG does the transformations once the day is complete. Loading
is event-driven; transforming runs once per business date, in order.

## Tests

`tests/test_airflow_dag.py` checks the SQL templating in CI. The DAG structure test runs
where Airflow is installed (skipped in CI); it was run locally with Airflow 2.10.
