from datetime import date

import pytest

from skypoints.dates import age_on, parse_date


@pytest.mark.parametrize(
    ("value", "fmt", "expected"),
    [
        ("20101012", "%Y%m%d", date(2010, 10, 12)),   # enrollment / flight date
        ("03051985", "%m%d%Y", date(1985, 3, 5)),     # DOB
        (None, "%Y%m%d", None),
    ],
)
def test_parse_date(value, fmt, expected):
    assert parse_date(value, fmt) == expected


@pytest.mark.parametrize("value", ["3051985", "2010-10-12", "20241301", "2010101A"])
def test_invalid_dates_raise(value):
    with pytest.raises(ValueError):
        parse_date(value, "%Y%m%d" if value != "3051985" else "%m%d%Y")


def test_age_before_and_after_birthday():
    assert age_on(date(1985, 3, 5), date(2024, 1, 15)) == 38
    assert age_on(date(1985, 3, 5), date(2024, 3, 5)) == 39
