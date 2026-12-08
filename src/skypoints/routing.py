"""Latest record wins, then split members into their country tables."""

from datetime import date

import pandas as pd

from .dates import age_on, stale_on

# The feed has no record-update timestamp, so "latest" is the newest file (its name
# carries YYYYMMDD_HHMMSSTT), then the later row within that file.
ORDER = ["business_date", "source_file", "source_row"]


def latest_records(rows: pd.DataFrame, key: str = "member_id") -> pd.DataFrame:
    """Keep one row per member: the latest one by ORDER."""
    if rows.empty:
        return rows
    ordered = rows.sort_values(ORDER, kind="stable")
    return ordered.drop_duplicates(subset=[key], keep="last").reset_index(drop=True)


def merge_current(current: pd.DataFrame | None, incoming: pd.DataFrame,
                  key: str = "member_id") -> pd.DataFrame:
    """Apply today's valid rows to the previous MEMBER_CURRENT."""
    combined = incoming if current is None or current.empty else pd.concat([current, incoming])
    return latest_records(combined, key)


def refresh_derived(current: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Recalculate Age and Stale_Member for EVERY current member as of one date.

    A member who is missing from later files would otherwise keep the values from the
    day their row was loaded (e.g. Stale_Member = 'N' two years after their last
    flight). as_of_date labels the date the values are true for.
    """
    current = current.copy()
    current["age"] = [age_on(d, as_of) for d in current["dob"]]
    current["stale_member"] = [stale_on(f, as_of) for f in current["last_flight_date"]]
    current["as_of_date"] = as_of
    return current


def split_by_country(current: pd.DataFrame, cfg: dict) -> dict[str, pd.DataFrame]:
    """Return {target_table: members}. Rebuilt from MEMBER_CURRENT, so a member who
    moved country appears only in the new country's table."""
    return {
        country["target_table"]: current[current["country_code"] == code].reset_index(drop=True)
        for code, country in cfg["countries"].items()
    }
