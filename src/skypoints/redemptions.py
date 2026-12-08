"""Flatten the JSON redemption feed and join it to members."""

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

VALID_STATUS = {"COMPLETED", "PENDING", "CANCELLED", "FAILED"}
FLAT_COLUMNS = ["txn_id", "member_id", "feed_date", "txn_date", "partner",
                "miles_redeemed", "status"]


def load_documents(path: Path) -> list[dict]:
    """Read a feed that is either one JSON object or a JSON array of objects."""
    data = json.loads(Path(path).read_text())
    return data if isinstance(data, list) else [data]


def _date(value):
    try:
        return datetime.strptime(str(value), "%Y%m%d").date()
    except (TypeError, ValueError):
        return None


def flatten(documents: list[dict]):
    """One row per redemption. Returns (flat, rejects)."""
    rows, rejects, seen = [], [], set()
    for doc in documents:
        for item in doc.get("redemptions") or []:
            row = {
                "txn_id": item.get("txn_id"),
                "member_id": None if doc.get("member_id") is None else str(doc["member_id"]),
                "feed_date": _date(doc.get("feed_date")),
                "txn_date": _date(item.get("txn_date")),
                "partner": item.get("partner"),
                "miles_redeemed": item.get("miles_redeemed"),
                "status": str(item.get("status") or "").upper() or None,
            }
            errors = []
            if not row["txn_id"]:
                errors.append("MISSING_TXN_ID")
            elif row["txn_id"] in seen:
                errors.append("DUPLICATE_TXN_ID")
            if not row["member_id"]:
                errors.append("MISSING_MEMBER_ID")
            if row["feed_date"] is None or row["txn_date"] is None:
                errors.append("INVALID_DATE")
            elif row["txn_date"] > row["feed_date"]:
                errors.append("TXN_AFTER_FEED_DATE")
            if not isinstance(row["miles_redeemed"], int) or row["miles_redeemed"] <= 0:
                errors.append("INVALID_MILES")
            if row["status"] not in VALID_STATUS:
                errors.append("INVALID_STATUS")

            if errors:
                rejects.append({**row, "errors": "; ".join(errors)})
            else:
                seen.add(row["txn_id"])
                rows.append(row)

    flat = pd.DataFrame(rows, columns=FLAT_COLUMNS, dtype=object)
    return flat, pd.DataFrame(rejects, columns=[*FLAT_COLUMNS, "errors"], dtype=object)


def join_members(flat: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:
    """LEFT JOIN redemptions to members on member_id = source_member_id.

    Every redemption is kept; member_found flags the ones with no profile. Member IDs
    that are not unique among current members (e.g. per-file row numbers 1, 2, 3) are
    left out of the lookup, so one redemption can never match two people.
    """
    lookup = current[["source_member_id", "member_name", "country_code", "tier_code"]]
    lookup = lookup.dropna(subset=["source_member_id"])
    lookup = lookup.drop_duplicates(subset=["source_member_id"], keep=False)
    joined = flat.merge(lookup, how="left", left_on="member_id", right_on="source_member_id")
    joined["member_found"] = joined["member_name"].notna()
    return joined.drop(columns="source_member_id")
