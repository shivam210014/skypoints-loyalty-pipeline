"""End-to-end runs on the sample files."""

import shutil
from pathlib import Path

import pandas as pd

from skypoints.pipeline import run

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
PDF_FILE = "SKYPOINTS_MEMBERS_20240115_000000.txt"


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
