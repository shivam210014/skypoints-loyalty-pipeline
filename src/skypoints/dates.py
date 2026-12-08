"""Parse source dates with one fixed format per column."""

from datetime import date, datetime

DATE_DIGITS = 8  # every date in the spec is 8 characters (YYYYMMDD / MMDDYYYY)
STALE_AFTER_DAYS = 90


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


# Age and Stale_Member are not facts: they depend on the date you ask. These two
# functions are the only definition of them, and always take the as-of date explicitly.
# The SQL twins are MEMBER_AGE() and STALE_FLAG() in sql/snowflake/05_functions.sql.

def age_on(dob: date | None, as_of: date) -> int | None:
    """Whole years between dob and as_of; None if dob is unknown."""
    if dob is None:
        return None
    had_birthday = (as_of.month, as_of.day) >= (dob.month, dob.day)
    return as_of.year - dob.year - (0 if had_birthday else 1)


def stale_on(last_flight: date | None, as_of: date) -> str | None:
    """'Y' if more than 90 days since the last flight, 'N' if not, None if never flown."""
    if last_flight is None:
        return None
    return "Y" if (as_of - last_flight).days > STALE_AFTER_DAYS else "N"
