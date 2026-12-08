"""
### SkyPoints daily pipeline

Runs the Snowflake SQL in `sql/snowflake/` once per business date, in order:

```
copy_raw ─► wait_for_members ─────┐
         └► wait_for_redemptions ─┤
                                  ▼
load_staging ─► validate ─► route_members ─► redemptions ─► dq_gate ─► dq_report
```

* **Business date** = `{{ ds }}`, the start of the run's data interval. The run that
  starts at 02:00 on 16 Jan processes the files for 15 Jan.
* **One day at a time, in order** (`max_active_runs=1`, `depends_on_past=True`): a day
  only runs once the previous day succeeded, so "latest record wins" sees days in order.
* **1-day lookback**: each transformation step runs for the previous business date and
  then the run date, so a batch that arrived after its own day's run is picked up by
  the next run.
* **Safe to retry, backfill and look back**: every SQL step is idempotent
  (delete-then-insert per business date, MERGE that only applies newer records, COPY
  that skips loaded files), so reprocessing a date never moves data backwards.
* **The run fails** if the files never arrive, a step fails, or a must-pass data-quality
  check is false; Airflow then retries and emails the on-call address.

Setup (once): a Snowflake connection `snowflake_skypoints` (account, user, role,
warehouse ETL_WH, database SKYPOINTS), and the 0x setup files run once in Snowflake.
"""

from datetime import datetime, timedelta

from airflow.providers.common.sql.operators.sql import (
    SQLCheckOperator,
    SQLExecuteQueryOperator,
)
from airflow.providers.common.sql.sensors.sql import SqlSensor
from skypoints_sql import DQ_GATE_SQL, FILES_ARRIVED_SQL, LOOKBACK_DAYS, daily_sql

from airflow import DAG

CONN_ID = "snowflake_skypoints"

# (task_id, SQL file) for the transformation steps, in run order
STEPS = [
    ("load_staging", "10_load_staging.sql"),
    ("validate", "11_validate.sql"),
    ("route_members", "12_route_members.sql"),
    ("redemptions", "13_redemptions.sql"),
]

default_args = {
    "owner": "data-engineering",
    "depends_on_past": True,             # day N waits for day N-1 to succeed
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
    "email_on_failure": True,
    "email": ["data-alerts@example.com"],  # placeholder: the team's on-call address
}

with DAG(
    dag_id="skypoints_daily",
    description="Load, validate and route SkyPoints members; flatten redemptions",
    start_date=datetime(2024, 1, 15),
    schedule="0 2 * * *",                # 02:00 UTC daily, for the previous day
    catchup=False,                       # backfill on purpose: airflow dags backfill ...
    max_active_runs=1,
    default_args=default_args,
    doc_md=__doc__,
    tags=["skypoints", "snowflake"],
) as dag:

    # 1. Load any new files (also a catch-up if Snowpipe already loaded them)
    copy_raw = SQLExecuteQueryOperator(
        task_id="copy_raw",
        conn_id=CONN_ID,
        sql=daily_sql("09_copy_raw.sql"),
        split_statements=True,
        autocommit=True,
    )

    # 2. Wait until both of the day's feeds are in the raw tables
    waits = [
        SqlSensor(
            task_id=f"wait_for_{feed}",
            conn_id=CONN_ID,
            sql=sql,
            mode="reschedule",           # frees the worker slot between checks
            poke_interval=10 * 60,
            timeout=6 * 60 * 60,         # give up (and alert) after 6 hours
        )
        for feed, sql in FILES_ARRIVED_SQL.items()
    ]

    # 3. Transformations, one task per SQL file. Each runs for the previous business
    #    date and then the run date (LOOKBACK_DAYS), so late batches are picked up.
    steps = [
        SQLExecuteQueryOperator(
            task_id=task_id,
            conn_id=CONN_ID,
            sql=daily_sql(filename, lookback_days=LOOKBACK_DAYS),
            split_statements=True,
            # Each statement commits on its own; 12_route_members.sql opens its own
            # BEGIN TRANSACTION ... COMMIT around the MERGE and the routing.
            autocommit=True,
        )
        for task_id, filename in STEPS
    ]

    # 4. Must-pass checks: any FALSE fails the run
    dq_gate = SQLCheckOperator(task_id="dq_gate", conn_id=CONN_ID, sql=DQ_GATE_SQL)

    # 5. Full check report (quarantine reasons, unusual IDs, ...) into the task log
    dq_report = SQLExecuteQueryOperator(
        task_id="dq_report",
        conn_id=CONN_ID,
        sql=daily_sql("14_dq_checks.sql"),
        split_statements=True,
        autocommit=True,
        show_return_value_in_logs=True,
    )

    copy_raw >> waits
    waits >> steps[0]
    for upstream, downstream in zip(steps, steps[1:], strict=False):
        upstream >> downstream
    steps[-1] >> dq_gate >> dq_report
