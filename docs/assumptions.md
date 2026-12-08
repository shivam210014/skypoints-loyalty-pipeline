# Assumptions and data findings

Everything here comes from the PDF brief: its design document, field layout table, the
sample flat file, the JSON feed and the sample staging table.

## 1. Input

The source system sends **one pipe-delimited member file a day for all countries**,
plus a JSON redemption feed.

- File name: `SKYPOINTS_MEMBERS_<YYYYMMDD>_<HHMMSS>.txt`. The brief says the design
  document specifies a name string and a `YYYYMMDD` / `HHMMSS` date-time format; the
  date in the name is used as the **business date**.
- Records: `|H|` header, then `|D|` details. The leading pipe produces an empty first
  field, which is dropped.
- Fields are mapped **by header name**, not position. The sample header has 10 fields
  while the layout table lists 11 (Post_Code is missing), so a position-based load
  would shift columns.
- Header changes (schema drift):

  | Header change | Result |
  |---|---|
  | Optional column missing (Post_Code) | file loads, column NULL, reported |
  | Unknown extra column (e.g. Member_Type) | file loads, column ignored, reported as `UNKNOWN_HEADER_COLUMNS`; the raw line still keeps its value |
  | Mandatory column missing (Member_Name, Member_Id, Enrollment_Date) | **that file is rejected**, other files still load, exit code 2 |
  | A renamed column | add the new name to `header_columns` in the config |
  | A different layout (tabs, no `\|H\|`) | a different contract: rejected, needs its own feed definition |

> Note: an earlier version of this repo read three per-country Excel files instead.
> Re-reading the brief showed the flat file is the input, so that path was removed.

## 2. Member key

The layout table marks **Member Name** as the key column, but names are not unique,
while **Member ID** is mandatory and identifies the person. Decision:

- `member_id` is the key for latest-record-wins, MEMBER_CURRENT and the redemption join.
- Member Name uniqueness is still checked and **reported** (names used by several IDs).
- The key is one setting (`member_key` in `config/countries.yaml`).

## 3. Latest record wins

The feed has no record-update timestamp. "Latest" is therefore the **newest file**
(names sort chronologically because they carry `YYYYMMDD_HHMMSS`), then the **later row**
within that file. The order comes from the file itself, never from the time the pipeline
runs, so replaying an old file cannot override newer data. In SQL only the file's base
name is compared, not its stage path. In production I would ask the source for an update timestamp or
sequence number, so a late re-sent file cannot override newer data.

Demo: Ravi is in IND on 2024-01-15 and USA on 2024-01-16, so he ends up only in
`TABLE_USA`.

## 4. Dates, Age and Stale_Member

- Enrollment and last flight dates are `YYYYMMDD`. DOB is `MMDDYYYY`: the sample value
  `03051985` cannot be `YYYYMMDD`. Every date must be exactly 8 digits; the format is
  never guessed.
- Age and Stale_Member are computed as of the **business date**, so re-running a day
  gives the same values. `Stale_Member = 'Y'` when more than 90 days have passed since
  the last flight (exactly 90 is `'N'`), NULL if there is no flight date.

## 5. Issues visible in the sample, and how each is caught

| Issue in the brief | Check |
|---|---|
| Header has no Post_Code though the layout lists it | header mapped by name; `HEADER_MISSING_COLUMNS` file issue |
| Country codes mixed: `USA`, `IND`, `CAN` (ISO-3), `AU` (ISO-2), `PHIL` (neither) | `country_aliases` / `COUNTRY_MAP` to ISO-3; unknown code quarantined |
| Member IDs of different lengths: 223457, 22345, 2256 | `unusual_member_ids` report (flag, not reject) |
| Staging DOB `3051985`: leading zero lost | land everything as text; dates must be 8 digits |
| Staging lost Agent_Name for 4 of 5 rows | raw-vs-staging column-loss check |
| Staging column named `County` | column names come from the spec, not typed by hand |
| Member Name marked as key, but names repeat | name-uniqueness report; key is Member ID |

## 6. Validation rules (a row is quarantined with every reason that applies)

- Field count matches the header; field lengths from the layout table
- Mandatory: Member Name, Member ID, Enrollment Date
- Country present and known (needed to route the member)
- Tier in GLD / SLV / PLT; Is_Active in A / I; Post Code numeric
- No enrollment, flight or DOB date after the business date
- Last flight not before enrollment; DOB before enrollment; age at most 120
- Member ID unique within a file
- One trailing pipe on a record is tolerated; any other field-count mismatch is not

Redemption feed: `redemptions` must be a list of objects; txn ID present and unique;
partner present; miles a positive integer (`true` or `"5000"` is rejected); status in
COMPLETED / PENDING / CANCELLED / FAILED; transaction date not after the feed date.

## 7. Redemption join

LEFT JOIN `REDEMPTION_FLAT.member_id = MEMBER_CURRENT.member_id`, so no redemption is
lost; `member_found` flags redemptions whose member has no profile yet. In the sample,
both redemptions belong to Elena (223457). The join uses the member's **current**
country; reporting by the country at redemption time would need member history (SCD2).

## 8. Out of scope (kept simple on purpose)

- Member history (SCD2): MEMBER_CURRENT holds the latest row only.
- The local runner keeps MEMBER_CURRENT between runs in `out/member_current.pkl`.
- Country tables are listed explicitly in the routing SQL (one pair per country).
