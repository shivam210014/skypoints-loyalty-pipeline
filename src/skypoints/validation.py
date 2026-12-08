"""Data-quality rules. Failing rows are quarantined with their reasons, never dropped."""

import pandas as pd

MANDATORY = ["member_name", "member_id", "enrollment_date"]
VALID_TIERS = {"GLD", "SLV", "PLT"}
VALID_ACTIVE = {"A", "I"}
MAX_AGE = 120


def row_errors(row: dict, field_lengths: dict | None = None) -> list[str]:
    errors = list(row["errors"])

    # Field lengths from the spec's layout table
    for col, max_len in (field_lengths or {}).items():
        if row[col] is not None and len(str(row[col])) > max_len:
            errors.append(f"TOO_LONG:{col}>{max_len}")

    for col in MANDATORY:
        already_invalid = any(e.startswith(f"INVALID_DATE:{col}") for e in errors)
        if row[col] is None and not already_invalid:
            errors.append(f"MISSING_MANDATORY:{col}")

    if row["country"] is not None and row["country_code"] is None:
        errors.append(f"UNKNOWN_COUNTRY:{row['country']}")
    if row["country"] is None:
        errors.append("MISSING_COUNTRY")      # optional in the spec, but needed to route
    if row["tier_code"] is not None and row["tier_code"] not in VALID_TIERS:
        errors.append(f"INVALID_TIER:{row['tier_code']}")
    if row["is_active"] is not None and row["is_active"] not in VALID_ACTIVE:
        errors.append(f"INVALID_IS_ACTIVE:{row['is_active']}")
    if row["post_code"] is not None and not str(row["post_code"]).isdigit():
        errors.append(f"POST_CODE_NOT_NUMERIC:{row['post_code']}")   # INT in the spec

    enrolled, flight, dob = row["enrollment_date"], row["last_flight_date"], row["dob"]
    # No date may be after the file's business date (a future flight would otherwise
    # give a negative day count and Stale_Member = 'N').
    for col, value in (("enrollment_date", enrolled), ("last_flight_date", flight),
                       ("dob", dob)):
        if value and value > row["business_date"]:
            errors.append(f"FUTURE_DATE:{col}")
    if enrolled and flight and flight < enrolled:
        errors.append("FLIGHT_BEFORE_ENROLLMENT")
    if enrolled and dob and dob >= enrolled:
        errors.append("DOB_NOT_BEFORE_ENROLLMENT")
    if row["age"] is not None and row["age"] > MAX_AGE:      # negative age = future DOB
        errors.append(f"AGE_OUT_OF_RANGE:{row['age']}")
    return errors


def validate(staged: pd.DataFrame, key: str = "member_id",
             field_lengths: dict | None = None):
    """Split staged rows into (valid, quarantine)."""
    staged = staged.copy()
    staged["errors"] = [row_errors(r, field_lengths) for r in staged.to_dict("records")]

    # Key-column uniqueness: the same key twice in one file is ambiguous.
    dup = staged.duplicated(subset=["source_file", key], keep=False) & staged[key].notna()
    for i in staged.index[dup]:
        staged.at[i, "errors"] = [*staged.at[i, "errors"], f"DUPLICATE_KEY_IN_FILE:{key}"]

    bad = staged["errors"].map(bool)
    valid = staged[~bad].drop(columns="errors").reset_index(drop=True)
    quarantine = staged[bad].reset_index(drop=True)
    quarantine["errors"] = quarantine["errors"].map("; ".join)
    return valid, quarantine
