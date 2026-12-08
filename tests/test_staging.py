from datetime import date

import pandas as pd

from skypoints.config import load_config
from skypoints.staging import to_staging

CFG = load_config()
BUSINESS_DATE = date(2026, 12, 8)


def raw_row(**overrides):
    row = {
        "source_file": "IND.xlsx", "source_row": 2, "country_code": "IND",
        "source_member_id": "1", "member_name": "Vikas", "tier_code": "slv",
        "dob": "12/1/1998", "enrollment_date": "1/1/2022",
        "last_flight_date": "6/15/2022", "member_type": "I",
    }
    row.update(overrides)
    return row


def stage(**overrides):
    return to_staging(pd.DataFrame([raw_row(**overrides)]), CFG, BUSINESS_DATE).iloc[0]


def test_types_dates_and_derives_age():
    row = stage()
    assert row["dob"] == date(1998, 12, 1)
    assert row["age"] == 28
    assert row["tier_code"] == "SLV"
    assert row["errors"] == []


def test_stale_flag_boundary_is_strictly_more_than_90_days():
    assert stage(last_flight_date="9/9/2026")["stale_member"] == "N"   # exactly 90 days
    assert stage(last_flight_date="9/8/2026")["stale_member"] == "Y"   # 91 days


def test_missing_dob_and_flight_give_null_age_and_flag():
    row = stage(dob=None, last_flight_date=None)
    assert row["age"] is None
    assert row["stale_member"] is None


def test_invalid_date_is_recorded_not_raised():
    row = stage(enrollment_date="13/13/2021")
    assert row["enrollment_date"] is None
    assert row["errors"] == ["INVALID_DATE:enrollment_date=13/13/2021"]
