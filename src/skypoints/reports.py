"""Data-quality reports: issues worth flagging that should not reject a row."""

import pandas as pd

TEXT_COLUMNS = ["member_name", "member_id", "tier_code", "agent_name", "state",
                "country", "post_code", "is_active"]


def names_with_several_ids(valid: pd.DataFrame) -> list[str]:
    """Member Name is the spec's key column: report names used by more than one ID."""
    ids_per_name = valid.groupby("member_name")["member_id"].nunique()
    return sorted(ids_per_name[ids_per_name > 1].index)


def unusual_member_ids(valid: pd.DataFrame) -> list[str]:
    """IDs whose length differs from the usual one (sample: 22345 and 2256 vs 223457),
    a sign of truncation or lost leading zeros."""
    ids = valid["member_id"].dropna().astype(str)
    if ids.empty:
        return []
    usual = ids.str.len().mode().iloc[0]
    return sorted(ids[ids.str.len() != usual].unique())


def column_loss(raw: pd.DataFrame, staged: pd.DataFrame) -> dict[str, dict]:
    """Columns with fewer non-empty values in staging than in raw.

    The PDF's staging table lost Agent_Name for 4 of 5 rows; this check catches that.
    """
    loss = {}
    for col in TEXT_COLUMNS:
        raw_count, stg_count = int(raw[col].notna().sum()), int(staged[col].notna().sum())
        if stg_count < raw_count:
            loss[col] = {"raw": raw_count, "staging": stg_count}
    return loss
