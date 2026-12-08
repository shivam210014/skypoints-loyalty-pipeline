"""Rebuild the sample input files in data/sample/ from the values in the brief.

The cell types mimic the supplied workbooks: AUS uses real Excel dates (plus the text
values NULL and 2021-13-13), USA stores dates as integers that lost their leading zero,
and IND stores dates as M/D/YYYY text.

Run: python scripts/make_sample_data.py
"""

import json
from datetime import date
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).resolve().parents[1] / "data" / "sample"

AUS = [
    ["Unique ID", "Member Name", "Tier Type", "Date of Birth", "Date of Enrollment",
     "Date of Flight"],
    [1, "Mike", "PLT", "NULL", date(2022, 5, 11), date(2022, 8, 1)],
    [2, "Jonnathan", "GLD", date(1997, 12, 13), "2021-13-13", date(2022, 1, 5)],
    [3, "Cristina", "SLV", date(1998, 3, 12), date(2022, 3, 12), date(2022, 3, 20)],
]

USA = [
    ["ID", "Name", "TierCode", "EnrollmentDate", "FlightDate"],
    [1, "Sam", "PLT", 6152022, 8202022],
    [2, "John", "SLV", 1052022, 1152022],
    [3, "Mike", "GLD", 12282021, 12302021],
]

IND = [
    ["ID", "Name", "DOB", "TierCode", "EnrollmentDate", "Individual or Corporate",
     "Flight Date"],
    [1, "Vikas", "12/1/1998", "SLV", "1/1/2022", "I", "6/15/2022"],
    [2, "Rahul", "8/13/1982", "GLD", "3/5/2022", "C", "3/10/2022"],
    [3, "Sameer", "8/13/1952", "GLD", "2/20/2022", "I", "2/25/2022"],
]

REDEMPTIONS = [
    {
        "member_id": "223457",
        "feed_date": "20240115",
        "redemptions": [
            {"txn_id": "RX10091", "txn_date": "20240110", "partner": "AeroLink",
             "miles_redeemed": 12000, "status": "COMPLETED"},
            {"txn_id": "RX10092", "txn_date": "20240113", "partner": "SkyPoints",
             "miles_redeemed": 5000, "status": "PENDING"},
        ],
    }
]


def write_workbook(path: Path, rows: list[list]) -> None:
    wb = Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    wb.save(path)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    write_workbook(OUT / "AUS.xlsx", AUS)
    write_workbook(OUT / "USA.xlsx", USA)
    write_workbook(OUT / "IND.xlsx", IND)
    (OUT / "redemptions.json").write_text(json.dumps(REDEMPTIONS, indent=2) + "\n")
    print(f"Sample data written to {OUT}")


if __name__ == "__main__":
    main()
