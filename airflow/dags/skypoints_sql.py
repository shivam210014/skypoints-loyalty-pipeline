"""SQL helpers for the SkyPoints Airflow DAG.

Kept free of Airflow imports so it can be unit-tested without installing Airflow.
"""

import os
import re
from pathlib import Path

# Where the Snowflake SQL files are. In a deployed Airflow, set SKYPOINTS_SQL_DIR to the
# folder the repo's sql/snowflake/ files are synced to.
SQL_DIR = Path(os.environ.get(
    "SKYPOINTS_SQL_DIR",
    Path(__file__).resolve().parents[2] / "sql" / "snowflake",
))

# Airflow's run date. With a daily schedule, {{ ds }} is the start of the data interval,
# i.e. the business date whose files are being processed.
RUN_DATE = "{{ ds }}"

_SET_BUSINESS_DATE = re.compile(
    r"^\s*SET\s+BUSINESS_DATE\s*=.*?;[ \t]*$", re.IGNORECASE | re.MULTILINE
)


def daily_sql(filename: str, sql_dir: Path | None = None) -> str:
    """Return a daily SQL file with its hand-set business date replaced by the run date.

    The files keep `SET BUSINESS_DATE = '2024-01-15';` so they can still be run by hand
    in a Snowflake worksheet; Airflow swaps that line for `{{ ds }}`, which it renders
    per run.
    """
    text = (Path(sql_dir or SQL_DIR) / filename).read_text()
    body = _SET_BUSINESS_DATE.sub("", text)
    return f"SET BUSINESS_DATE = '{RUN_DATE}';\n{body}"


# The must-pass checks from 14_dq_checks.sql as one row of booleans. SQLCheckOperator
# fails the task (and so the run) if any column is FALSE.
DQ_GATE_SQL = f"""
SELECT
    (SELECT COUNT(*) FROM (SELECT MEMBER_ID FROM SKYPOINTS.CORE.MEMBER_CURRENT
                           GROUP BY MEMBER_ID HAVING COUNT(*) > 1)) = 0
        AS NO_DUPLICATE_MEMBERS,
    (SELECT COUNT(*) FROM (
         SELECT MEMBER_ID FROM (
                       SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_USA
             UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_INDIA
             UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_PHILIPPINES
             UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_CANADA
             UNION ALL SELECT MEMBER_ID FROM SKYPOINTS.CORE.TABLE_AUSTRALIA)
         GROUP BY MEMBER_ID HAVING COUNT(*) > 1)) = 0
        AS ONE_COUNTRY_PER_MEMBER,
    (SELECT COUNT(*) FROM SKYPOINTS.CORE.MEMBER_CURRENT)
      = (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_USA)
      + (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_INDIA)
      + (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_PHILIPPINES)
      + (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_CANADA)
      + (SELECT COUNT(*) FROM SKYPOINTS.CORE.TABLE_AUSTRALIA)
        AS COUNTRY_TABLES_ADD_UP,
    (SELECT COUNT(*) FROM SKYPOINTS.RAW.RAW_MEMBER WHERE BUSINESS_DATE = '{RUN_DATE}')
      = (SELECT COUNT(*) FROM SKYPOINTS.STAGING.STG_MEMBER WHERE BUSINESS_DATE = '{RUN_DATE}')
        AS RAW_EQUALS_STAGING
"""

# Did today's files arrive? SqlSensor keeps waiting while this returns 0.
FILES_ARRIVED_SQL = {
    "members": f"SELECT COUNT(*) FROM SKYPOINTS.RAW.RAW_MEMBER_LINE "
               f"WHERE BUSINESS_DATE = '{RUN_DATE}'",
    "redemptions": f"SELECT COUNT(*) FROM SKYPOINTS.RAW.RAW_REDEMPTION "
                   f"WHERE BUSINESS_DATE = '{RUN_DATE}'",
}
