"""Read the source system's pipe-delimited member file.

Layout (from the design document):
    |H|Member_Name|Member_Id|Enrollment_Date|...|Is_Active     <- header record
    |D|Elena|223457|20101012|...|A                              <- detail records
"""

import re
from datetime import date, datetime
from pathlib import Path

import pandas as pd

MEMBER_COLUMNS = [
    "member_name", "member_id", "enrollment_date", "last_flight_date", "tier_code",
    "agent_name", "state", "country", "post_code", "dob", "is_active",
]
LINEAGE_COLUMNS = ["source_file", "source_row", "business_date"]


# The brief's design document gives the file's date and time format as YYYYMMDD and
# HHMMSSTT (TT = hundredths of a second). We assume both are in the file name:
#     SKYPOINTS_MEMBERS_<YYYYMMDD>_<HHMMSSTT>.txt
# Both parts have a fixed width, so sorting file names also sorts them by time.
FILE_TIMESTAMP = re.compile(r"_(\d{8})_(\d{8})\.[^.]+$")


def business_date_from_name(name: str) -> date:
    """SKYPOINTS_MEMBERS_20240115_00000000.txt -> 2024-01-15

    Raises ValueError unless the name ends in a real date (YYYYMMDD) and a real time
    (HHMMSSTT), so a file is never loaded with a guessed date.
    """
    match = FILE_TIMESTAMP.search(name)
    if not match:
        raise ValueError(f"{name}: file name has no _YYYYMMDD_HHMMSSTT timestamp")
    day, time = match.groups()
    try:
        business_date = datetime.strptime(day, "%Y%m%d").date()
        datetime.strptime(time[:6], "%H%M%S")          # TT (hundredths) is 00-99
    except ValueError as err:
        raise ValueError(f"{name}: invalid date or time in file name ({day}_{time})") from err
    return business_date


def read_member_file(path: Path, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    """Return (rows, file_issues). Raise ValueError if the file cannot be loaded.

    Every value stays text. Detail fields are mapped by the header's names:
    - an unknown extra column is ignored and reported (the file still loads);
    - a missing optional column (e.g. Post_Code) is NULL and reported;
    - a missing MANDATORY column rejects the whole file.
    A detail row with the wrong number of fields keeps an error and is quarantined later.
    """
    path = Path(path)
    feed = cfg["feed"]
    delimiter = feed["delimiter"]
    nulls = set(cfg["null_tokens"])
    business_date = business_date_from_name(path.name)

    header, rows, issues = None, [], []
    for line_no, line in enumerate(path.read_text().splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        fields = [f.strip() for f in line.split(delimiter)]
        if line.startswith(delimiter):
            fields = fields[1:]                      # leading pipe gives an empty field
        record_type, values = fields[0].upper(), fields[1:]

        if record_type == "H":
            if values and values[-1] == "":
                values = values[:-1]                 # trailing pipe on the header
            # Unknown names map to None: their values are skipped, but they keep their
            # position so the known columns after them still line up.
            header = [feed["header_columns"].get(v) for v in values]
            unknown = [v for v in values if v not in feed["header_columns"]]
            if unknown:
                issues.append(f"UNKNOWN_HEADER_COLUMNS:{','.join(unknown)}")
            missing_mandatory = [c for c in feed["mandatory_columns"] if c not in header]
            if missing_mandatory:
                raise ValueError(
                    f"{path.name}: header is missing mandatory columns {missing_mandatory}")
            missing = [c for c in MEMBER_COLUMNS if c not in header]
            if missing:
                issues.append(f"HEADER_MISSING_COLUMNS:{','.join(missing)}")

        elif record_type == "D":
            if header is None:
                raise ValueError(f"{path.name}: detail record before the header")
            # A trailing pipe adds one empty field. Drop it only when that makes the
            # count match, so a genuinely empty last field (no trailing pipe) is kept.
            if len(values) == len(header) + 1 and values[-1] == "":
                values = values[:-1]
            row = dict.fromkeys(MEMBER_COLUMNS)
            for col, value in zip(header, values, strict=False):
                if col is not None:                  # None = unknown column, ignored
                    row[col] = None if value in nulls else value
            errors = []
            if len(values) != len(header):
                errors.append(f"FIELD_COUNT:{len(values)} fields, header has {len(header)}")
            rows.append({"source_file": path.name, "source_row": line_no,
                         "business_date": business_date, **row, "errors": errors})
        else:
            issues.append(f"UNKNOWN_RECORD_TYPE:line {line_no}")

    if header is None:
        raise ValueError(f"{path.name}: no |H| header record")
    columns = [*LINEAGE_COLUMNS, *MEMBER_COLUMNS, "errors"]
    return pd.DataFrame(rows, columns=columns, dtype=object), issues
