"""Parse source dates with one fixed format per column."""

from datetime import date, datetime

DATE_DIGITS = 8  # every date in the spec is 8 characters (YYYYMMDD / MMDDYYYY)


def parse_date(value: str | None, fmt: str) -> date | None:
    """Return a date, None for a missing value, or raise ValueError if invalid.

    The value must be exactly 8 digits. This catches the defect in the sample staging
    table, where DOB 03051985 lost its leading zero and became 3051985.
    The format is never guessed: a value that does not match it is an error.
    """
    if value is None:
        return None
    text = str(value).strip()
    if len(text) != DATE_DIGITS or not text.isdigit():
        raise ValueError(f"expected {DATE_DIGITS} digits, got {text!r}")
    return datetime.strptime(text, fmt).date()


def age_on(dob: date, as_of: date) -> int:
    """Whole years between dob and as_of."""
    had_birthday = (as_of.month, as_of.day) >= (dob.month, dob.day)
    return as_of.year - dob.year - (0 if had_birthday else 1)
