"""End-to-end run on the sample files."""

from datetime import date
from pathlib import Path

import pandas as pd

from skypoints.pipeline import run

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
BUSINESS_DATE = date(2026, 12, 8)


def test_end_to_end_on_sample_files(tmp_path):
    summary = run(SAMPLE, BUSINESS_DATE, tmp_path, SAMPLE / "redemptions.json")

    assert summary["rows_read"] == 9
    assert summary["rows_quarantined"] == 1          # Jonnathan, month 13
    assert summary["members_current"] == 7           # Mike's USA row replaced
    assert summary["country_tables"] == {
        "TABLE_AUSTRALIA": 2, "TABLE_USA": 2, "TABLE_INDIA": 3,
    }
    assert summary["names_in_several_countries"] == ["Mike"]
    assert summary["redemptions"] == 2
    assert summary["redemptions_unmatched"] == 2     # no profile carries ID 223457

    aus = pd.read_csv(tmp_path / "table_australia.csv")
    assert sorted(aus["member_name"]) == ["Cristina", "Mike"]
    quarantine = pd.read_csv(tmp_path / "member_quarantine.csv")
    assert quarantine["errors"].tolist() == ["INVALID_DATE:enrollment_date=2021-13-13"]


def test_rerunning_the_same_day_changes_nothing(tmp_path):
    first = run(SAMPLE, BUSINESS_DATE, tmp_path)
    second = run(SAMPLE, BUSINESS_DATE, tmp_path)
    assert first == second
