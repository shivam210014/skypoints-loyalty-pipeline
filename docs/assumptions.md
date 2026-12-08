# Assumptions and data findings

Findings from the PDF brief and the three supplied files (AUS.xlsx, USA.xlsx, IND.xlsx).
The brief names USA and IND as .csv, but all three were supplied as Excel workbooks.

## 1. Source formats differ per country

| | AUS | USA | IND |
|---|---|---|---|
| Format | xlsx | xlsx | xlsx |
| Date format | `YYYY-MM-DD` | `MMDDYYYY`, leading zeros lost (`6152022`) | `M/D/YYYY` |
| DOB | present (one literal `NULL`) | **column missing** | present |
| Country | from file name | from file name | from file name |
| Extra column | – | – | `Individual or Corporate` (I/C) |

**Decision:** `config/countries.yaml` maps each file's columns, by name, onto one common
member layout, with one fixed date format per file. A value that fails that format is
quarantined, never re-guessed row by row (`12/1/1998` would otherwise be ambiguous).
`Individual or Corporate` is kept as `member_type`; it is not the spec's `Is_Active`.

## 2. Member key

The spec marks **Member Name** as the key column and Member ID as not a key. The supplied
files have no real member ID: `ID` / `Unique ID` are per-file row numbers (1, 2, 3 in every
file), so the name is the only identifier shared across countries.

**Decision:** follow the spec and match members on name, so Mike (USA, then AUS) is
recognised as one member who moved. `member_key` in the config makes it a one-line change
to a real ID. Every name found in more than one country is reported, because at
production scale name matching would merge different people who share a name.

## 3. Latest record wins

Order: later **business date** first, then later **last flight date**, then source file
and row as a final deterministic tie-break. A missing flight date loses to a known one.
On the sample data both of Mike's rows arrive the same day; AUS (last flight 2022-08-01)
beats USA (2021-12-30), so Mike ends up only in `TABLE_AUSTRALIA`.

## 4. Age and Stale_Member

Both are computed as of the **business date** of the load, not the current date, so
re-running a past day reproduces the same values. `Stale_Member = 'Y'` when more than 90
days have passed since the last flight (exactly 90 is `'N'`), and NULL if there is no
flight date. Age is NULL when DOB is missing (all of USA, and Mike in AUS).

## 5. Validation rules (a row is quarantined with every reason that applies)

| Rule | Example in the data |
|---|---|
| Mandatory: member name, enrollment date | – |
| Date must match the country's format | Jonnathan, AUS: `2021-13-13` (month 13) |
| Tier in GLD / SLV / PLT | – |
| Member type in I / C | – |
| Last flight not before enrollment | – |
| DOB before enrollment; age 0–120 | – |
| Key unique within a file | – |
| Name in several countries (report, not reject) | Mike: AUS and USA |

Issues visible in the PDF sample that the design also covers: DOB losing its leading
zero in staging (`3051985`) is prevented by landing everything as text; mixed country
codes (`AU`, `PHIL`) are mapped to ISO-3 by `country_aliases`; the header omitting
`Post_Code` is handled because columns are mapped by name, not position.

## 6. Redemption join

Redemptions join to members on `member_id = source_member_id` with a LEFT JOIN, so no
redemption is lost; `member_found` flags the unmatched ones. The feed's `223457` matches
no supplied member, and the files' IDs 1–3 are not unique, so on this data every
redemption is reported as unmatched. Once the profile feed carries the spec's global
`Member_Id`, the same join matches without code changes.

## 7. Out of scope (kept simple on purpose)

- Agent name, state, post code and Is_Active are in the schema but absent from the files.
- Member history (SCD2) is not kept; MEMBER_CURRENT holds the latest row only.
- The local runner keeps MEMBER_CURRENT between runs in `out/member_current.pkl`.
