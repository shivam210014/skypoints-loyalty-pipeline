"""Data-quality rules. Failing rows are quarantined with their reasons, never dropped."""

import pandas as pd

MANDATORY = ["member_name", "enrollment_date"]
VALID_TIERS = {"GLD", "SLV", "PLT"}
VALID_MEMBER_TYPES = {"I", "C"}
MAX_AGE = 120


def row_errors(row: dict) -> list[str]:
    errors = list(row["errors"])

    for col in MANDATORY:
        already_invalid = any(e.startswith(f"INVALID_DATE:{col}") for e in errors)
        if row[col] is None and not already_invalid:
            errors.append(f"MISSING_MANDATORY:{col}")

    if row["tier_code"] is not None and row["tier_code"] not in VALID_TIERS:
        errors.append(f"INVALID_TIER:{row['tier_code']}")
    if row["member_type"] is not None and row["member_type"] not in VALID_MEMBER_TYPES:
        errors.append(f"INVALID_MEMBER_TYPE:{row['member_type']}")

    enrolled, flight, dob = row["enrollment_date"], row["last_flight_date"], row["dob"]
    if enrolled and flight and flight < enrolled:
        errors.append("FLIGHT_BEFORE_ENROLLMENT")
    if enrolled and dob and dob >= enrolled:
        errors.append("DOB_NOT_BEFORE_ENROLLMENT")
    if row["age"] is not None and not 0 <= row["age"] <= MAX_AGE:
        errors.append(f"AGE_OUT_OF_RANGE:{row['age']}")
    return errors


def validate(staged: pd.DataFrame, key: str = "member_name"):
    """Split staged rows into (valid, quarantine)."""
    staged = staged.copy()
    staged["errors"] = [row_errors(r) for r in staged.to_dict("records")]

    # Key-column uniqueness: the same key twice in one file is ambiguous.
    dup = staged.duplicated(subset=["source_file", key], keep=False) & staged[key].notna()
    for i in staged.index[dup]:
        staged.at[i, "errors"] = [*staged.at[i, "errors"], f"DUPLICATE_KEY_IN_FILE:{key}"]

    bad = staged["errors"].map(bool)
    valid = staged[~bad].drop(columns="errors").reset_index(drop=True)
    quarantine = staged[bad].reset_index(drop=True)
    quarantine["errors"] = quarantine["errors"].map("; ".join)
    return valid, quarantine


def names_in_several_countries(valid: pd.DataFrame, key: str = "member_name") -> pd.DataFrame:
    """Report keys seen in more than one country (moves, or two people sharing a name)."""
    counts = valid.groupby(key)["country_code"].agg(lambda s: sorted(set(s)))
    multi = counts[counts.map(len) > 1]
    return multi.rename("countries").reset_index()
