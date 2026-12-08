import pytest

from skypoints.config import country_for_file, load_config


def test_loads_the_three_countries():
    cfg = load_config()
    assert set(cfg["countries"]) == {"AUS", "USA", "IND"}
    assert cfg["member_key"] == "member_name"


def test_country_is_taken_from_the_file_name():
    cfg = load_config()
    assert country_for_file("data/IND.xlsx", cfg) == "IND"
    assert country_for_file("USA_20261208.xlsx", cfg) == "USA"
    assert country_for_file("notes.txt", cfg) is None


def test_missing_config_key_is_rejected(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("member_key: member_name\ncountries:\n  XYZ:\n    format: xlsx\n")
    with pytest.raises(ValueError, match="XYZ"):
        load_config(bad)
