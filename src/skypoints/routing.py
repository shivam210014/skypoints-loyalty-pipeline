"""Latest record wins, then split members into their country tables."""

import pandas as pd

# Later business date wins; on the same day, the later last flight wins.
# Source file and row make the order deterministic when everything else ties.
ORDER = ["business_date", "last_flight_date", "source_file", "source_row"]


def latest_records(rows: pd.DataFrame, key: str = "member_name") -> pd.DataFrame:
    """Keep one row per member: the latest one by ORDER."""
    if rows.empty:
        return rows
    ordered = rows.sort_values(
        ORDER, key=lambda col: col.map(lambda v: (v is not None, v)), kind="stable"
    )
    return ordered.drop_duplicates(subset=[key], keep="last").reset_index(drop=True)


def merge_current(current: pd.DataFrame | None, incoming: pd.DataFrame,
                  key: str = "member_name") -> pd.DataFrame:
    """Apply today's valid rows to yesterday's MEMBER_CURRENT."""
    combined = incoming if current is None or current.empty else pd.concat([current, incoming])
    return latest_records(combined, key)


def split_by_country(current: pd.DataFrame, cfg: dict) -> dict[str, pd.DataFrame]:
    """Return {target_table: members}. Rebuilt from MEMBER_CURRENT, so a member who
    moved country appears only in the new country's table."""
    return {
        country["target_table"]: current[current["country_code"] == code].reset_index(drop=True)
        for code, country in cfg["countries"].items()
    }
