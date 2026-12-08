from datetime import date

import pandas as pd

from skypoints.validation import names_in_several_countries, validate


def staged_row(**overrides):
    row = {
        "source_file": "IND.xlsx", "source_row": 2, "country_code": "IND",
        "source_member_id": "1", "member_name": "Vikas", "tier_code": "SLV",
        "dob": date(1998, 12, 1), "enrollment_date": date(2022, 1, 1),
        "last_flight_date": date(2022, 6, 15), "member_type": "I",
        "age": 28, "stale_member": "Y", "business_date": date(2026, 12, 8), "errors": [],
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
    assert errors_for(enrollment_date=None) == "MISSING_MANDATORY:enrollment_date"


def test_invalid_date_is_not_reported_twice():
    errs = errors_for(enrollment_date=None, errors=["INVALID_DATE:enrollment_date=2021-13-13"])
    assert errs == "INVALID_DATE:enrollment_date=2021-13-13"


def test_domain_and_date_sanity_rules():
    assert errors_for(tier_code="GOLD") == "INVALID_TIER:GOLD"
    assert errors_for(member_type="X") == "INVALID_MEMBER_TYPE:X"
    assert errors_for(last_flight_date=date(2021, 1, 1)) == "FLIGHT_BEFORE_ENROLLMENT"
    assert errors_for(dob=date(2023, 1, 1), age=3) == "DOB_NOT_BEFORE_ENROLLMENT"
    assert errors_for(dob=date(1890, 1, 1), age=136) == "AGE_OUT_OF_RANGE:136"


def test_duplicate_key_in_same_file_is_quarantined():
    rows = [staged_row(), staged_row(source_row=3)]
    valid, quarantine = validate(pd.DataFrame(rows, dtype=object))
    assert len(valid) == 0
    assert quarantine["errors"].tolist() == ["DUPLICATE_KEY_IN_FILE:member_name"] * 2


def test_reports_names_in_several_countries():
    rows = [staged_row(member_name="Mike", country_code="USA"),
            staged_row(member_name="Mike", country_code="AUS", source_file="AUS.xlsx")]
    report = names_in_several_countries(pd.DataFrame(rows, dtype=object))
    assert report.to_dict("records") == [{"member_name": "Mike", "countries": ["AUS", "USA"]}]
