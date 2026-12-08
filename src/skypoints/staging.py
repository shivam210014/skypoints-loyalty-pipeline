"""Raw rows -> typed staging rows with AGE and STALE_MEMBER."""

import pandas as pd

from .dates import age_on, parse_date

STALE_AFTER_DAYS = 90


def to_staging(raw: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Type each raw row and derive AGE and STALE_MEMBER as of the row's business date.

    - Dates are parsed with the column's fixed format; invalid ones become None and are
      recorded in the row's `errors` list so validation can quarantine the row.
    - The raw Country value is mapped to ISO-3 (`country_code`); unknown codes stay None.
    - The business date comes from the file name, so re-running a day gives the same
      Age and Stale_Member.
    """
    formats = cfg["feed"]["date_formats"]
    aliases = cfg["country_aliases"]
    rows = []
    for rec in raw.to_dict("records"):
        row = dict(rec)
        row["errors"] = list(rec.get("errors") or [])
        business_date = rec["business_date"]

        for col, fmt in formats.items():
            try:
                row[col] = parse_date(rec[col], fmt)
            except ValueError:
                row[col] = None
                row["errors"].append(f"INVALID_DATE:{col}={rec[col]}")

        for col in ("tier_code", "is_active"):
            if row[col] is not None:
                row[col] = row[col].upper()
        country = rec["country"]
        row["country_code"] = aliases.get(country.upper()) if country else None

        row["age"] = age_on(row["dob"], business_date) if row["dob"] else None
        flight = row["last_flight_date"]
        row["stale_member"] = (
            None if flight is None
            else "Y" if (business_date - flight).days > STALE_AFTER_DAYS
            else "N"
        )
        rows.append(row)

    return pd.DataFrame(rows, dtype=object)
