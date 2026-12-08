# SkyPoints Loyalty Pipeline

[![CI](https://github.com/shivam210014/skypoints-loyalty-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/shivam210014/skypoints-loyalty-pipeline/actions/workflows/ci.yml)

Data pipeline for the SkyPoints airline loyalty program (Incubyte Data Engineer assessment).

The source system sends one pipe-delimited member file a day for all countries, plus a
JSON feed of partner-airline redemptions. The pipeline validates the members, derives
`Age` and `Stale_Member`, and routes each member to their country's table, with
**latest record wins** when a member moves country.

## Architecture

```
SKYPOINTS_MEMBERS_<YYYYMMDD>_<HHMMSSTT>.txt
   ─► RAW_MEMBER_LINE (every line as received)
   ─► RAW_MEMBER      (fields split by header name, all text)
   ─► STG_MEMBER      (typed, Age, Stale_Member, ISO-3 country) ─► MEMBER_QUARANTINE
   ─► MEMBER_CURRENT  (one row per Member_Id, latest record wins)
   ─► TABLE_USA / TABLE_INDIA / TABLE_PHILIPPINES / TABLE_CANADA / TABLE_AUSTRALIA

redemptions.json ─► RAW_REDEMPTION (VARIANT) ─► REDEMPTION_FLAT (one row per txn)
                                                 └─ LEFT JOIN MEMBER_CURRENT ON member_id
```

- **Snowflake SQL** (`sql/snowflake/`) is the production path.
- **Python + pandas** (`src/skypoints/`) applies the same rules locally, so the pipeline
  can be run, tested and demoed without a Snowflake account.

## Quick start

Requires Python 3.11+. Step-by-step instructions for Windows (setup, tests, a demo
script and git commands) are in [docs/running_locally.md](docs/running_locally.md).

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest                                   # run the tests
python -m skypoints --input data/sample  # run both sample days
```

`data/sample/` holds the PDF's sample file (2024-01-15), a day-2 file (2024-01-16) and
the PDF's redemption feed. Output (abridged):

```json
{
  "rows_read": 10,
  "rows_quarantined": 4,
  "quarantine_reasons": {
    "MISSING_MANDATORY:member_id": 1,
    "INVALID_DATE:enrollment_date=20241301": 1,
    "UNKNOWN_COUNTRY:XYZ": 1,
    "INVALID_DATE:dob=3051985": 1
  },
  "unusual_member_ids": ["22345", "2256"],
  "members_current": 5,
  "country_tables": { "TABLE_USA": 2, "TABLE_INDIA": 0, "TABLE_PHILIPPINES": 1,
                      "TABLE_CANADA": 1, "TABLE_AUSTRALIA": 1 },
  "redemptions": 2,
  "redemptions_unmatched": 0
}
```

The command exits with code **2** when rows are quarantined, so a scheduler can alert.
Age and Stale_Member in the country tables are calculated as of the latest file's date;
`--as-of 2026-01-16` shows the same members as they would look on that day.
Each layer is written to `out/` as CSV.

## Running it every day

Snowflake runs the production pipeline; Airflow schedules it. The DAG
`airflow/dags/skypoints_daily.py` runs once per business date:
`copy_raw` → wait for both feeds → `10` → `11` → `12` → `13` → a data-quality gate that
fails the run on any must-pass check → the full check report. Days run one at a time and
in order, each run also reprocesses the previous day to pick up late batches, and every
step is idempotent, so retries, backfills and the lookback are safe. In
production, Snowpipe would load files as they land, and the DAG transforms each
completed day. See [airflow/README.md](airflow/README.md).

## What happens to the sample data

| Day | Row | Result | Why |
|---|---|---|---|
| 1 | Elena, Ravi, Mateo, Nora, Jacob | one per country table | `AU` → AUS, `PHIL` → PHL |
| 1 | Nora 22345, Jacob 2256 | loaded, reported | unusual member ID length |
| 1 | whole file | reported | header has no Post_Code |
| 2 | Ravi | moves IND → `TABLE_USA` | newer file wins |
| 2 | Priya | quarantined | Member ID missing |
| 2 | Amit | quarantined | enrollment date `20241301` (month 13) |
| 2 | Liam | quarantined | unknown country `XYZ` |
| 2 | Chloe | quarantined | DOB `3051985` lost its leading zero |
| – | RX10091, RX10092 | joined to Elena | member_id 223457 |

## Deliverables map

| # | Deliverable | Snowflake | Python |
|---|---|---|---|
| 1 | DDL: raw, staging, country tables | `01_raw.sql` – `06_views.sql` | – |
| 2 | Staging with Age, Stale_Member | `10_load_staging.sql` | `flatfile.py`, `staging.py` |
| 3 | Split by country, latest record wins | `12_route_members.sql` | `routing.py` |
| 4 | Flatten JSON, join to members | `13_redemptions.sql` | `redemptions.py` |
| 5 | Data validations | `11_validate.sql`, `14_dq_checks.sql` | `validation.py`, `reports.py` |
| 6 | Live demo | – | `python -m skypoints` |
| – | Daily scheduling | `09_copy_raw.sql` + all of the above | `airflow/dags/skypoints_daily.py` |

## Repository layout

| Path | Purpose |
|---|---|
| `config/countries.yaml` | Feed layout, date formats, field lengths, country codes, target tables |
| `sql/snowflake/` | Setup (`0x`, run once) and daily steps (`09`–`14`), run in file order |
| `airflow/` | Daily DAG that runs the Snowflake steps per business date ([details](airflow/README.md)) |
| `src/skypoints/` | `flatfile` → `staging` → `validation` → `routing` → `redemptions`, wired in `pipeline` |
| `tests/` | Unit tests per module plus end-to-end tests |
| `data/sample/` | Sample member files and redemption feed |
| `docs/` | [Running locally](docs/running_locally.md), [assumptions](docs/assumptions.md), [scaling notes](docs/scaling.md) and [how the project evolved](docs/evolution.md) |

## Key decisions

- **Everything lands as text first**, so no value is lost in conversion (`03051985`).
- **Fields are mapped by header name**, so the header without Post_Code still loads.
- **Member ID is the key**: the spec marks Member Name, but names repeat. Name
  uniqueness is still reported. See [assumptions](docs/assumptions.md#2-member-key).
- **Latest = newest file, then later row**, because the feed has no update timestamp.
- **Age and Stale_Member have one definition and an explicit as-of date.** Staging uses
  the file's business date (re-runs match); the `V_TABLE_<COUNTRY>` views use today, so
  a member missing from later files is never left with an out-of-date value.
- **Bad rows are quarantined with reasons**, never silently dropped.

## How the solution evolved

Built in seven waves: setup, a first full pipeline, a correction of the input format,
a logic review, schema-drift handling, time-dependent columns and daily automation. See [docs/evolution.md](docs/evolution.md) for
diagrams of each wave and the problem it solved.

## How AI was used

AI (Claude) was used to analyse the brief, propose the design, and draft code and
tests. Each step was reviewed, run and committed separately. One example of reviewing
its output: the first version read per-country Excel files; re-checking against the
brief showed the input is the single flat file, and the history shows that correction.
