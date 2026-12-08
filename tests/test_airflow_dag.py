"""Tests for the Airflow DAG.

The SQL helpers are tested always. The DAG itself is loaded only where Airflow is
installed (CI does not install it), so those tests are skipped otherwise.
"""

import sys
from pathlib import Path

import pytest

DAGS = Path(__file__).resolve().parents[1] / "airflow" / "dags"
sys.path.insert(0, str(DAGS))

from skypoints_sql import (  # noqa: E402
    DQ_GATE_SQL,
    FILES_ARRIVED_SQL,
    business_dates,
    daily_sql,
)

DAILY_FILES = ["09_copy_raw.sql", "10_load_staging.sql", "11_validate.sql",
               "12_route_members.sql", "13_redemptions.sql", "14_dq_checks.sql"]


@pytest.mark.parametrize("filename", DAILY_FILES)
def test_daily_sql_uses_the_run_date_once(filename):
    sql = daily_sql(filename)
    assert sql.startswith("SET BUSINESS_DATE = '{{ ds }}';")
    assert sql.count("SET BUSINESS_DATE") == 1           # the hand-set date is removed
    assert "'2024-01-15'" not in sql


def test_hand_set_date_is_replaced(tmp_path):
    (tmp_path / "x.sql").write_text("-- header\nSET BUSINESS_DATE = '2024-01-15';\nSELECT 1;\n")
    assert daily_sql("x.sql", tmp_path) == \
        "SET BUSINESS_DATE = '{{ ds }}';\n-- header\n\nSELECT 1;\n"


def test_lookback_runs_yesterday_then_today(tmp_path):
    (tmp_path / "x.sql").write_text("SET BUSINESS_DATE = '2024-01-15';\nSELECT 1;\n")
    assert daily_sql("x.sql", tmp_path, lookback_days=1) == (
        "SET BUSINESS_DATE = '{{ macros.ds_add(ds, -1) }}';\n\nSELECT 1;\n"
        "SET BUSINESS_DATE = '{{ ds }}';\n\nSELECT 1;\n"
    )
    assert business_dates(2) == ["{{ macros.ds_add(ds, -2) }}",
                                 "{{ macros.ds_add(ds, -1) }}", "{{ ds }}"]


def test_gate_and_sensors_are_templated_on_the_run_date():
    assert DQ_GATE_SQL.count("{{ ds }}") == 2
    assert DQ_GATE_SQL.count("{{ macros.ds_add(ds, -1) }}") == 2   # covers the lookback
    assert all("{{ ds }}" in sql for sql in FILES_ARRIVED_SQL.values())


def test_dag_loads_with_tasks_in_order():
    pytest.importorskip("airflow")
    from airflow.models import DagBag

    bag = DagBag(dag_folder=str(DAGS), include_examples=False)
    assert bag.import_errors == {}
    dag = bag.dags["skypoints_daily"]          # no metadata database needed
    assert dag.max_active_runs == 1
    order = ["load_staging", "validate", "route_members", "redemptions", "dq_gate",
             "dq_report"]
    for upstream, downstream in zip(order, order[1:], strict=False):
        assert downstream in dag.get_task(upstream).downstream_task_ids
    assert {"wait_for_members", "wait_for_redemptions"} == \
        dag.get_task("copy_raw").downstream_task_ids
