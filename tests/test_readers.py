from pathlib import Path

from skypoints.config import load_config
from skypoints.readers import MEMBER_COLUMNS, read_member_file

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"
CFG = load_config()


def test_maps_columns_by_name_and_adds_lineage():
    df = read_member_file(SAMPLE / "IND.xlsx", "IND", CFG)
    assert list(df.columns) == ["source_file", "source_row", "country_code", *MEMBER_COLUMNS]
    first = df.iloc[0]
    assert first["member_name"] == "Vikas"
    assert first["member_type"] == "I"
    assert first["source_file"] == "IND.xlsx"
    assert first["source_row"] == 2
    assert first["country_code"] == "IND"


def test_missing_source_column_becomes_null():
    df = read_member_file(SAMPLE / "USA.xlsx", "USA", CFG)
    assert df["dob"].isna().all()  # USA has no DOB column


def test_null_token_is_read_as_missing():
    df = read_member_file(SAMPLE / "AUS.xlsx", "AUS", CFG)
    mike = df[df["member_name"] == "Mike"].iloc[0]
    assert mike["dob"] is None


def test_ids_are_kept_as_text():
    df = read_member_file(SAMPLE / "USA.xlsx", "USA", CFG)
    assert df["source_member_id"].tolist() == ["1", "2", "3"]
