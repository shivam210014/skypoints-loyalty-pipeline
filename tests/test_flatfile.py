from datetime import date
from pathlib import Path

import pytest

from skypoints.config import load_config
from skypoints.flatfile import business_date_from_name, read_member_file

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
PDF_FILE = SAMPLE / "SKYPOINTS_MEMBERS_20240115_00000000.txt"
CFG = load_config()
HEADER = ("|H|Member_Name|Member_Id|Enrollment_Date|Last_Flight_Date|Tier_Code|Agent_Name"
          "|State|Country|DOB|Is_Active")


def write(tmp_path, *lines, name="SKYPOINTS_MEMBERS_20240116_00000000.txt"):
    path = tmp_path / name
    path.write_text("\n".join(lines) + "\n")
    return path


def test_reads_pdf_sample_with_text_values_and_lineage():
    rows, issues = read_member_file(PDF_FILE, CFG)
    assert len(rows) == 5
    elena = rows.iloc[0]
    assert elena["member_name"] == "Elena"
    assert elena["member_id"] == "223457"
    assert elena["dob"] == "03051985"            # leading zero kept: everything is text
    assert elena["agent_name"] == "Sam"
    assert elena["country"] == "USA"
    assert elena["source_row"] == 2
    assert elena["business_date"] == date(2024, 1, 15)
    assert issues == ["HEADER_MISSING_COLUMNS:post_code"]


def test_maps_fields_by_header_name_including_post_code(tmp_path):
    path = write(tmp_path,
                 "|H|Member_Id|Member_Name|Enrollment_Date|Country|Post_Code",
                 "|D|900001|Asha|20240101|IND|56001")
    rows, issues = read_member_file(path, CFG)
    assert rows.iloc[0]["member_name"] == "Asha"
    assert rows.iloc[0]["post_code"] == "56001"
    assert rows.iloc[0]["dob"] is None
    assert "post_code" not in issues[0]


def test_wrong_field_count_is_recorded_on_the_row(tmp_path):
    path = write(tmp_path, HEADER, "|D|Elena|223457|20101012")
    rows, _ = read_member_file(path, CFG)
    assert rows.iloc[0]["errors"] == ["FIELD_COUNT:3 fields, header has 10"]


def test_empty_values_become_none(tmp_path):
    path = write(tmp_path, HEADER, "|D|Elena|223457|20101012||GLD||CA|USA||A")
    row = read_member_file(path, CFG)[0].iloc[0]
    assert row["last_flight_date"] is None and row["agent_name"] is None


def test_business_date_comes_from_file_name():
    assert business_date_from_name("SKYPOINTS_MEMBERS_20240116_09300000.txt") == \
        date(2024, 1, 16)


@pytest.mark.parametrize("name", [
    "members.txt",                                  # no timestamp
    "SKYPOINTS_MEMBERS_20240116_093000.txt",        # HHMMSS: 6 digits, spec says HHMMSSTT
    "SKYPOINTS_MEMBERS_20241301_00000000.txt",      # month 13
    "SKYPOINTS_MEMBERS_20240116_25000000.txt",      # hour 25
])
def test_file_name_without_a_valid_timestamp_is_rejected(name):
    with pytest.raises(ValueError):
        business_date_from_name(name)


def test_file_without_header_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="header"):
        read_member_file(write(tmp_path, "|D|Elena|223457"), CFG)


def test_trailing_pipe_is_tolerated(tmp_path):
    detail = "|D|Elena|223457|20101012|20121013|GLD|Sam|CA|USA|03051985|A|"
    path = write(tmp_path, HEADER + "|", detail)
    row = read_member_file(path, CFG)[0].iloc[0]
    assert row["errors"] == []
    assert row["is_active"] == "A"


def test_empty_last_field_without_trailing_pipe_is_kept(tmp_path):
    detail = "|D|Elena|223457|20101012|20121013|GLD|Sam|CA|USA|03051985|"
    path = write(tmp_path, HEADER, detail)
    row = read_member_file(path, CFG)[0].iloc[0]
    assert row["errors"] == []
    assert row["is_active"] is None


def test_extra_column_is_ignored_and_reported(tmp_path):
    path = write(tmp_path,
                 "|H|Member_Name|Member_Id|Member_Type|Enrollment_Date|Country",
                 "|D|Vikas|900001|I|20220101|IND")
    rows, issues = read_member_file(path, CFG)
    vikas = rows.iloc[0]
    # known columns after the extra one still line up
    assert (vikas["member_id"], vikas["enrollment_date"], vikas["country"]) == \
        ("900001", "20220101", "IND")
    assert vikas["errors"] == []
    assert "UNKNOWN_HEADER_COLUMNS:Member_Type" in issues


def test_missing_optional_column_still_loads(tmp_path):
    path = write(tmp_path, "|H|Member_Name|Member_Id|Enrollment_Date", "|D|Asha|900002|20240101")
    rows, issues = read_member_file(path, CFG)
    assert rows.iloc[0]["country"] is None
    assert issues[0].startswith("HEADER_MISSING_COLUMNS:")


def test_missing_mandatory_column_rejects_the_file(tmp_path):
    path = write(tmp_path, "|H|Member_Name|Enrollment_Date|Country", "|D|Asha|20240101|IND")
    with pytest.raises(ValueError, match="mandatory columns \\['member_id'\\]"):
        read_member_file(path, CFG)
