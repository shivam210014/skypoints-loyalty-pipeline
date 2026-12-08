from datetime import date

import pandas as pd

from skypoints.config import load_config
from skypoints.staging import to_staging

CFG = load_config()
BUSINESS_DATE = date(2024, 1, 15)


def raw_row(**overrides):
    row = {
        "source_file": "SKYPOINTS_MEMBERS_20240115_00000000.txt", "source_row": 2,
        "business_date": BUSINESS_DATE, "member_name": "Elena", "member_id": "223457",
        "enrollment_date": "20101012", "last_flight_date": "20121013", "tier_code": "gld",
        "agent_name": "Sam", "state": "CA", "country": "USA", "post_code": None,
        "dob": "03051985", "is_active": "a", "errors": [],
    }
    row.update(overrides)
    return row


def stage(**overrides):
    return to_staging(pd.DataFrame([raw_row(**overrides)], dtype=object), CFG).iloc[0]


def test_types_dates_and_derives_age():
    row = stage()
    assert row["dob"] == date(1985, 3, 5)
    assert row["enrollment_date"] == date(2010, 10, 12)
    assert row["age"] == 38
    assert row["tier_code"] == "GLD" and row["is_active"] == "A"
    assert row["errors"] == []


def test_country_codes_are_mapped_to_iso3():
    assert stage(country="AU")["country_code"] == "AUS"
    assert stage(country="PHIL")["country_code"] == "PHL"
    assert stage(country="XYZ")["country_code"] is None


def test_stale_flag_boundary_is_strictly_more_than_90_days():
    assert stage(last_flight_date="20231017")["stale_member"] == "N"   # exactly 90 days
    assert stage(last_flight_date="20231016")["stale_member"] == "Y"   # 91 days


def test_missing_dob_and_flight_give_null_age_and_flag():
    row = stage(dob=None, last_flight_date=None)
    assert row["age"] is None and row["stale_member"] is None


def test_truncated_dob_is_recorded_not_raised():
    row = stage(dob="3051985")
    assert row["dob"] is None
    assert row["errors"] == ["INVALID_DATE:dob=3051985"]
