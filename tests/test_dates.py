from datetime import date, datetime

import pytest

from skypoints.dates import age_on, parse_date


@pytest.mark.parametrize(
    ("value", "fmt", "pad", "expected"),
    [
        ("2022-05-11", "%Y-%m-%d", None, date(2022, 5, 11)),   # AUS text
        (datetime(2022, 8, 1), "%Y-%m-%d", None, date(2022, 8, 1)),  # AUS Excel date
        (6152022, "%m%d%Y", 8, date(2022, 6, 15)),             # USA lost leading zero
        (12282021, "%m%d%Y", 8, date(2021, 12, 28)),           # USA already 8 digits
        ("6/15/2022", "%m/%d/%Y", None, date(2022, 6, 15)),    # IND unpadded
        (None, "%Y-%m-%d", None, None),
    ],
)
def test_parse_date(value, fmt, pad, expected):
    assert parse_date(value, fmt, pad) == expected


def test_invalid_month_raises():
    with pytest.raises(ValueError):
        parse_date("2021-13-13", "%Y-%m-%d")


def test_wrong_format_is_not_guessed():
    with pytest.raises(ValueError):
        parse_date("2022-06-15", "%m/%d/%Y")


def test_age_before_and_after_birthday():
    assert age_on(date(1998, 12, 1), date(2026, 12, 8)) == 28
    assert age_on(date(1998, 12, 9), date(2026, 12, 8)) == 27
