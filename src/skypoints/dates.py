"""Parse source dates with each country's single, fixed format."""

from datetime import date, datetime


def parse_date(value, fmt: str, zero_pad: int | None = None) -> date | None:
    """Return a date, None for a missing value, or raise ValueError if invalid.

    - A cell Excel already stores as a date is used as-is.
    - Otherwise the value must match `fmt`. Numeric values are left-padded with zeros
      to `zero_pad` digits first (USA: 6152022 -> 06152022).
    - The format is never guessed: a value that does not match is an error.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if zero_pad and text.isdigit():
        text = text.zfill(zero_pad)
    return datetime.strptime(text, fmt).date()


def age_on(dob: date, as_of: date) -> int:
    """Whole years between dob and as_of."""
    had_birthday = (as_of.month, as_of.day) >= (dob.month, dob.day)
    return as_of.year - dob.year - (0 if had_birthday else 1)
