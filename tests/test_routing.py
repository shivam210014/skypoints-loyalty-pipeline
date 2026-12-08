from datetime import date

import pandas as pd

from skypoints.config import load_config
from skypoints.routing import latest_records, merge_current, split_by_country

CFG = load_config()
DAY1, DAY2 = date(2026, 12, 8), date(2026, 12, 9)


def member(name, country, flight, business_date=DAY1, source_file=None, source_row=2):
    return {
        "member_name": name, "country_code": country, "last_flight_date": flight,
        "business_date": business_date, "source_file": source_file or f"{country}.xlsx",
        "source_row": source_row,
    }


def frame(*rows):
    return pd.DataFrame(list(rows), dtype=object)


def test_mike_moved_and_later_flight_wins():
    rows = frame(member("Mike", "USA", date(2021, 12, 30)),
                 member("Mike", "AUS", date(2022, 8, 1)))
    current = latest_records(rows)
    assert current[["member_name", "country_code"]].values.tolist() == [["Mike", "AUS"]]


def test_newer_business_date_beats_later_flight():
    rows = frame(member("Mike", "AUS", date(2022, 8, 1), DAY1),
                 member("Mike", "USA", date(2021, 12, 30), DAY2))
    assert latest_records(rows)["country_code"].tolist() == ["USA"]


def test_missing_flight_date_loses_to_known_date():
    rows = frame(member("Mike", "USA", None), member("Mike", "AUS", date(2022, 8, 1)))
    assert latest_records(rows)["country_code"].tolist() == ["AUS"]


def test_move_across_runs_updates_current():
    day1 = latest_records(frame(member("Mike", "USA", date(2021, 12, 30), DAY1)))
    day2 = merge_current(day1, frame(member("Mike", "AUS", date(2022, 8, 1), DAY2)))
    assert day2["country_code"].tolist() == ["AUS"]


def test_member_appears_only_in_new_country_table():
    current = latest_records(frame(member("Mike", "USA", date(2021, 12, 30)),
                                   member("Mike", "AUS", date(2022, 8, 1)),
                                   member("Vikas", "IND", date(2022, 6, 15))))
    tables = split_by_country(current, CFG)
    assert tables["TABLE_AUSTRALIA"]["member_name"].tolist() == ["Mike"]
    assert tables["TABLE_USA"].empty
    assert tables["TABLE_INDIA"]["member_name"].tolist() == ["Vikas"]
