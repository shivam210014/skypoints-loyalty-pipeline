"""Read a country workbook into the common raw member layout."""

from pathlib import Path

import pandas as pd

MEMBER_COLUMNS = [
    "source_member_id",
    "member_name",
    "tier_code",
    "dob",
    "enrollment_date",
    "last_flight_date",
    "member_type",
]


def clean_value(value, null_tokens):
    """Turn blanks, NaN and tokens like 'NULL' into None; strip text; ints stay ints."""
    if value is None or value is pd.NaT or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        value = value.strip()
        return None if value in null_tokens else value
    return value


def read_member_file(path: Path, country: str, cfg: dict) -> pd.DataFrame:
    """Read one workbook and map its columns, by name, onto MEMBER_COLUMNS.

    Adds lineage columns: source_file, source_row (the Excel row number) and
    country_code (taken from the file, as no file has a Country column).
    """
    path = Path(path)
    mapping = cfg["countries"][country]["columns"]
    df = pd.read_excel(path, dtype=object)
    df.columns = [str(c).strip() for c in df.columns]

    missing = sorted(set(mapping) - set(df.columns))
    if missing:
        raise ValueError(f"{path.name}: expected columns not found: {missing}")

    df = df[list(mapping)].rename(columns=mapping)
    for col in MEMBER_COLUMNS:
        if col not in df.columns:
            df[col] = None
    # Build row by row with dtype=object so pandas cannot turn None back into NaT/NaN.
    records = [
        {col: clean_value(rec[col], cfg["null_tokens"]) for col in MEMBER_COLUMNS}
        for rec in df.to_dict("records")
    ]
    df = pd.DataFrame(records, columns=MEMBER_COLUMNS, dtype=object)
    df["source_member_id"] = [None if v is None else str(v) for v in df["source_member_id"]]

    df.insert(0, "country_code", cfg["country_aliases"].get(country, country))
    df.insert(0, "source_row", range(2, len(df) + 2))  # row 1 is the header
    df.insert(0, "source_file", path.name)
    return df
