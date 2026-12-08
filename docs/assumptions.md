# Assumptions and data findings

Findings from the PDF brief and the three supplied files (AUS.xlsx, USA.xlsx, IND.xlsx).
The brief names USA and IND as .csv, but all three were supplied as Excel workbooks.
Each one names the decision taken. Filled in as each stage is built.

## Source formats differ per country

| | AUS | USA | IND |
|---|---|---|---|
| Format | xlsx | xlsx | xlsx |
| Date format | `YYYY-MM-DD` | `MMDDYYYY`, leading zeros lost (`6152022`) | `M/D/YYYY` |
| DOB | present (one literal `NULL`) | **column missing** | present |
| Country | from file name | from file name | from file name |
| Extra column | – | – | `Individual or Corporate` (I/C) |

**Decision:** one config entry per country maps its columns, by name, onto a common member
layout, with one fixed date format per file. Values that fail that format are quarantined,
never re-guessed row by row.

## Member key

The spec marks **Member Name** as the key column and Member ID as not a key. The supplied
files have no real member ID: `ID` / `Unique ID` are per-file row numbers (1, 2, 3 in every
file). The name is therefore the only identifier shared across countries.

**Decision:** follow the spec and match members on name across countries, so that Mike
(USA, then AUS) is recognised as one member who moved. The key is configurable. Every
name found in more than one country is reported, because name matching would merge
different people at production scale.

## To be completed in later stages

- Latest-record-wins ordering
- Age and Stale_Member as-of date
- Validation rules and quarantine reasons
- JSON redemption join
