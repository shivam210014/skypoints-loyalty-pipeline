from datetime import date

import pandas as pd

from skypoints.validation import validate


def staged_row(**overrides):
    row = {
        "source_file": "SKYPOINTS_MEMBERS_20240115_000000.txt", "source_row": 2,
        "business_date": date(2024, 1, 15), "member_name": "Elena", "member_id": "223457",
        "enrollment_date": date(2010, 10, 12), "last_flight_date": date(2012, 10, 13),
        "tier_code": "GLD", "agent_name": "Sam", "state": "CA", "country": "USA",
        "country_code": "USA", "post_code": None, "dob": date(1985, 3, 5),
        "is_active": "A", "age": 38, "stale_member": "Y", "errors": [],
    }
    row.update(overrides)
    return row


def errors_for(**overrides):
    _, quarantine = validate(pd.DataFrame([staged_row(**overrides)], dtype=object))
    return quarantine["errors"].iloc[0] if len(quarantine) else ""


def test_clean_row_is_valid():
    valid, quarantine = validate(pd.DataFrame([staged_row()], dtype=object))
    assert len(valid) == 1 and len(quarantine) == 0


def test_missing_mandatory_fields():
    assert errors_for(member_name=None) == "MISSING_MANDATORY:member_name"
    assert errors_for(member_id=None) == "MISSING_MANDATORY:member_id"
    assert errors_for(enrollment_date=None) == "MISSING_MANDATORY:enrollment_date"


def test_invalid_date_is_not_reported_twice():
    errs = errors_for(enrollment_date=None, errors=["INVALID_DATE:enrollment_date=20241301"])
    assert errs == "INVALID_DATE:enrollment_date=20241301"


def test_unknown_or_missing_country_cannot_be_routed():
    assert errors_for(country="XYZ", country_code=None) == "UNKNOWN_COUNTRY:XYZ"
    assert errors_for(country=None, country_code=None) == "MISSING_COUNTRY"


def test_domain_and_date_sanity_rules():
    assert errors_for(tier_code="GOLD") == "INVALID_TIER:GOLD"
    assert errors_for(last_flight_date=date(2009, 1, 1)) == "FLIGHT_BEFORE_ENROLLMENT"
    assert errors_for(dob=date(2011, 1, 1), age=13) == "DOB_NOT_BEFORE_ENROLLMENT"
    assert errors_for(dob=date(1890, 1, 1), age=134) == "AGE_OUT_OF_RANGE:134"


def test_duplicate_member_id_in_same_file_is_quarantined():
    rows = [staged_row(), staged_row(source_row=3, member_name="Elena B")]
    valid, quarantine = validate(pd.DataFrame(rows, dtype=object))
    assert len(valid) == 0
    assert quarantine["errors"].tolist() == ["DUPLICATE_KEY_IN_FILE:member_id"] * 2
