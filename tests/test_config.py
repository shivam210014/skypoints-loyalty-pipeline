import pytest

from skypoints.config import load_config


def test_loads_five_countries_and_member_id_key():
    cfg = load_config()
    assert set(cfg["countries"]) == {"USA", "IND", "PHL", "CAN", "AUS"}
    assert cfg["member_key"] == "member_id"
    assert cfg["countries"]["IND"]["target_table"] == "TABLE_INDIA"


def test_sample_country_codes_map_to_iso3():
    aliases = load_config()["country_aliases"]
    assert [aliases[c] for c in ["USA", "IND", "PHIL", "CAN", "AU"]] == \
        ["USA", "IND", "PHL", "CAN", "AUS"]


def test_alias_without_target_table_is_rejected(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "member_key: member_id\nnull_tokens: []\nfeed: {}\n"
        "country_aliases: {XY: XYZ}\ncountries: {USA: {target_table: TABLE_USA}}\n"
    )
    with pytest.raises(ValueError, match="XYZ"):
        load_config(bad)
