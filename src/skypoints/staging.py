"""Raw rows -> typed staging rows with AGE and STALE_MEMBER."""

from datetime import date

import pandas as pd

from .dates import age_on, parse_date

DATE_COLUMNS = ["dob", "enrollment_date", "last_flight_date"]
STALE_AFTER_DAYS = 90


def to_staging(raw: pd.DataFrame, cfg: dict, business_date: date) -> pd.DataFrame:
    """Type each raw row and derive AGE and STALE_MEMBER as of the business date.

    Dates that do not match the country's format are set to None and recorded in the
    row's `errors` list, so validation can quarantine the row with a reason.
    Using the business date (not today) means re-running a day gives the same result.
    """
    rows = []
    for rec in raw.to_dict("records"):
        country = cfg["countries"][rec["country_code"]]
        row = dict(rec)
        row["errors"] = []

        for col in DATE_COLUMNS:
            try:
                row[col] = parse_date(rec[col], country["date_format"],
                                      country.get("date_zero_pad"))
            except ValueError:
                row[col] = None
                row["errors"].append(f"INVALID_DATE:{col}={rec[col]}")

        if row["tier_code"] is not None:
            row["tier_code"] = str(row["tier_code"]).upper()

        row["age"] = age_on(row["dob"], business_date) if row["dob"] else None
        flight = row["last_flight_date"]
        row["stale_member"] = (
            None if flight is None
            else "Y" if (business_date - flight).days > STALE_AFTER_DAYS
            else "N"
        )
        row["business_date"] = business_date
        rows.append(row)

    return pd.DataFrame(rows, dtype=object)
