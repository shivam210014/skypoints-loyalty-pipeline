"""End-to-end runs on the sample files."""

import shutil
from datetime import date
from pathlib import Path

import pandas as pd

from skypoints.pipeline import run

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
PDF_FILE = "SKYPOINTS_MEMBERS_20240115_00000000.txt"


def pdf_only(tmp_path):
    folder = tmp_path / "in"
    folder.mkdir()
    shutil.copy(SAMPLE / PDF_FILE, folder)
    shutil.copy(SAMPLE / "redemptions.json", folder)
    return folder


def test_pdf_sample_routes_one_member_per_country(tmp_path):
    folder = pdf_only(tmp_path)
    summary = run(folder, tmp_path / "out", folder / "redemptions.json")

    assert summary["rows_read"] == 5
    assert summary["rows_quarantined"] == 0
    assert summary["country_tables"] == {
        "TABLE_USA": 1, "TABLE_INDIA": 1, "TABLE_PHILIPPINES": 1,
        "TABLE_CANADA": 1, "TABLE_AUSTRALIA": 1,
    }
    assert summary["file_issues"] == {PDF_FILE: ["HEADER_MISSING_COLUMNS:post_code"]}
    assert summary["unusual_member_ids"] == ["22345", "2256"]
    assert summary["column_loss_raw_to_staging"] == {}
    assert summary["redemptions"] == 2
    assert summary["redemptions_unmatched"] == 0          # both belong to Elena

    aus = pd.read_csv(tmp_path / "out" / "table_australia.csv", dtype=str)
    assert aus[["member_name", "country", "country_code"]].values.tolist() == \
        [["Jacob", "AU", "AUS"]]
    stg = pd.read_csv(tmp_path / "out" / "stg_member.csv", dtype=str)
    assert stg["age"].unique().tolist() == ["38"]
    assert stg["agent_name"].tolist() == ["Sam"] * 5      # not lost, unlike the PDF staging


def test_rerunning_the_same_files_changes_nothing(tmp_path):
    folder = pdf_only(tmp_path)
    first = run(folder, tmp_path / "out")
    second = run(folder, tmp_path / "out")
    assert first == second


def test_day_two_moves_ravi_and_quarantines_bad_rows(tmp_path):
    summary = run(SAMPLE, tmp_path / "out", SAMPLE / "redemptions.json")

    assert summary["rows_read"] == 10
    assert summary["rows_quarantined"] == 4
    assert summary["quarantine_reasons"] == {
        "MISSING_MANDATORY:member_id": 1,          # Priya
        "INVALID_DATE:enrollment_date=20241301": 1,  # Amit, month 13
        "UNKNOWN_COUNTRY:XYZ": 1,                  # Liam
        "INVALID_DATE:dob=3051985": 1,             # Chloe, DOB lost its leading zero
    }
    # Ravi moved IND -> USA on day 2: latest record wins
    assert summary["country_tables"] == {
        "TABLE_USA": 2, "TABLE_INDIA": 0, "TABLE_PHILIPPINES": 1,
        "TABLE_CANADA": 1, "TABLE_AUSTRALIA": 1,
    }
    usa = pd.read_csv(tmp_path / "out" / "table_usa.csv", dtype=str)
    ravi = usa[usa["member_name"] == "Ravi"].iloc[0]
    assert (ravi["tier_code"], ravi["post_code"], ravi["stale_member"]) == ("GLD", "10001", "N")


def test_extra_column_loads_and_bad_header_rejects_only_its_file(tmp_path):
    folder = pdf_only(tmp_path)
    (folder / "SKYPOINTS_MEMBERS_20240116_00000000.txt").write_text(
        "|H|Member_Name|Member_Id|Enrollment_Date|Country|Member_Type\n"
        "|D|Vikas|900001|20220101|IND|I\n")
    (folder / "SKYPOINTS_MEMBERS_20240117_00000000.txt").write_text(
        "|H|Member_Name|Enrollment_Date|Country\n|D|Asha|20220101|IND\n")

    summary = run(folder, tmp_path / "out")

    assert summary["file_issues"]["SKYPOINTS_MEMBERS_20240116_00000000.txt"][0] == \
        "UNKNOWN_HEADER_COLUMNS:Member_Type"
    assert list(summary["files_rejected"]) == ["SKYPOINTS_MEMBERS_20240117_00000000.txt"]
    assert summary["rows_read"] == 6                  # 5 from the PDF file + Vikas
    assert summary["country_tables"]["TABLE_INDIA"] == 2   # Ravi + Vikas


def test_country_tables_are_recalculated_as_of_the_requested_date(tmp_path):
    # Ravi's latest row is from 16 Jan 2024 (flew 10 Jan 2024): stale 'N' that day.
    default = run(SAMPLE, tmp_path / "a")
    assert default["as_of_date"] == "2024-01-16"
    ravi = pd.read_csv(tmp_path / "a" / "table_usa.csv", dtype=str).set_index("member_name")
    assert ravi.loc["Ravi", "stale_member"] == "N"

    # No new file for two years: the same members, viewed on 16 Jan 2026.
    later = run(SAMPLE, tmp_path / "b", as_of=date(2026, 1, 16))
    assert later["as_of_date"] == "2026-01-16"
    ravi = pd.read_csv(tmp_path / "b" / "table_usa.csv", dtype=str).set_index("member_name")
    assert (ravi.loc["Ravi", "stale_member"], ravi.loc["Ravi", "age"]) == ("Y", "40")

    # Staging is the record of each day and does not change.
    stg = pd.read_csv(tmp_path / "b" / "stg_member.csv", dtype=str)
    day2 = stg[(stg["member_name"] == "Ravi") & (stg["business_date"] == "2024-01-16")]
    assert day2["stale_member"].tolist() == ["N"]
