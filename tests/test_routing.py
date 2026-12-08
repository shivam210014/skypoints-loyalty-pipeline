from datetime import date

import pandas as pd

from skypoints.config import load_config
from skypoints.routing import latest_records, merge_current, refresh_derived, split_by_country

CFG = load_config()
DAY1 = ("SKYPOINTS_MEMBERS_20240115_00000000.txt", date(2024, 1, 15))
DAY2 = ("SKYPOINTS_MEMBERS_20240116_00000000.txt", date(2024, 1, 16))


def member(member_id, country, day=DAY1, source_row=2, name="Ravi"):
    return {"member_id": member_id, "member_name": name, "country_code": country,
            "source_file": day[0], "business_date": day[1], "source_row": source_row}


def frame(*rows):
    return pd.DataFrame(list(rows), dtype=object)


def test_newer_file_wins_when_member_moves():
    rows = frame(member("223458", "IND", DAY1), member("223458", "USA", DAY2))
    assert latest_records(rows)["country_code"].tolist() == ["USA"]


def test_input_order_does_not_matter():
    rows = frame(member("223458", "USA", DAY2), member("223458", "IND", DAY1))
    assert latest_records(rows)["country_code"].tolist() == ["USA"]


def test_later_row_wins_within_the_same_file():
    rows = frame(member("223458", "IND", source_row=2), member("223458", "CAN", source_row=7))
    assert latest_records(rows)["country_code"].tolist() == ["CAN"]


def test_move_across_runs_updates_current():
    day1 = latest_records(frame(member("223458", "IND", DAY1)))
    day2 = merge_current(day1, frame(member("223458", "USA", DAY2)))
    assert day2["country_code"].tolist() == ["USA"]


def test_member_appears_only_in_new_country_table():
    current = latest_records(frame(member("223458", "IND", DAY1),
                                   member("223458", "USA", DAY2),
                                   member("223457", "USA", DAY1, name="Elena")))
    tables = split_by_country(current, CFG)
    assert sorted(tables["TABLE_USA"]["member_name"]) == ["Elena", "Ravi"]
    assert tables["TABLE_INDIA"].empty
    assert set(tables) == {"TABLE_USA", "TABLE_INDIA", "TABLE_PHILIPPINES",
                           "TABLE_CANADA", "TABLE_AUSTRALIA"}


def test_refresh_recalculates_members_missing_from_later_files():
    ravi = {**member("223458", "USA", DAY2), "dob": date(1985, 3, 5),
            "last_flight_date": date(2024, 1, 10), "age": 38, "stale_member": "N"}
    two_years_later = refresh_derived(frame(ravi), date(2026, 1, 16)).iloc[0]
    assert two_years_later["stale_member"] == "Y"      # was 'N' when loaded
    assert two_years_later["age"] == 40                # was 38 when loaded
    assert two_years_later["as_of_date"] == date(2026, 1, 16)
