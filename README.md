# SkyPoints Loyalty Pipeline

[![CI](https://github.com/shivam210014/skypoints-loyalty-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/shivam210014/skypoints-loyalty-pipeline/actions/workflows/ci.yml)

Data pipeline for the SkyPoints airline loyalty program (Incubyte Data Engineer assessment).

It loads per-country member files and a partner-airline JSON redemption feed, validates
them, derives `Age` and `Stale_Member`, and routes each member to a country table using
**latest record wins** when a member moves country.

## Architecture

```
country files ─► RAW_MEMBER (all text + file lineage)
              ─► STG_MEMBER (typed, Age, Stale_Member) ─► MEMBER_QUARANTINE (row + reasons)
              ─► MEMBER_CURRENT (MERGE, latest record wins)
              ─► TABLE_AUSTRALIA / TABLE_USA / TABLE_INDIA

JSON feed     ─► RAW_REDEMPTION (VARIANT) ─► REDEMPTION_FLAT (one row per txn)
                                              └─ LEFT JOIN MEMBER_CURRENT
```

- **Snowflake SQL** (`sql/snowflake/`) is the production path.
- **Python + pandas** (`src/skypoints/`) applies the same rules locally, so the pipeline
  can be run, tested and demoed without a Snowflake account.

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

pytest                                         # run the tests
python -m skypoints --input data/sample --date 2026-12-08
```

Output on the sample files:

```json
{
  "rows_read": 9,
  "rows_valid": 8,
  "rows_quarantined": 1,
  "members_current": 7,
  "country_tables": { "TABLE_AUSTRALIA": 2, "TABLE_USA": 2, "TABLE_INDIA": 3 },
  "names_in_several_countries": ["Mike"],
  "redemptions": 2,
  "redemptions_rejected": 0,
  "redemptions_unmatched": 2
}
```

Each layer is written to `out/` as CSV: `raw_member`, `stg_member`, `member_quarantine`,
`member_current`, one file per country table, `redemption_flat`, and the reports.

To use the real files, put `AUS.xlsx`, `USA.xlsx` and `IND.xlsx` (and optionally
`redemptions.json`) in a folder and pass it with `--input`.

## What happens to the sample data

| Member | Result | Why |
|---|---|---|
| Jonnathan (AUS) | quarantined | enrollment date `2021-13-13` has month 13 |
| Mike (USA + AUS) | `TABLE_AUSTRALIA` only | same name in two countries; the AUS row has the later flight |
| USA members | Age is null | USA file has no DOB column |
| Everyone | `Stale_Member = Y` | all last flights are in 2021–2022 |
| Redemptions | unmatched | feed member `223457` is not in any file |

## Deliverables map

| # | Deliverable | Snowflake | Python |
|---|---|---|---|
| 1 | DDL: raw, staging, country tables | `01_raw.sql` – `04_redemption_tables.sql` | – |
| 2 | Staging with Age, Stale_Member | `10_load_staging.sql` | `staging.py` |
| 3 | Split by country, latest record wins | `12_route_members.sql` | `routing.py` |
| 4 | Flatten JSON, join to members | `13_redemptions.sql` | `redemptions.py` |
| 5 | Data validations | `11_validate.sql`, `14_dq_checks.sql` | `validation.py` |
| 6 | Live demo | – | `python -m skypoints` |

## Repository layout

| Path | Purpose |
|---|---|
| `config/countries.yaml` | Per-country file type, column mapping and date format |
| `sql/snowflake/` | DDL (`0x`) and transformations (`1x`), run in file order |
| `src/skypoints/` | `readers` → `staging` → `validation` → `routing` → `redemptions`, wired in `pipeline` |
| `tests/` | Unit tests per module plus an end-to-end test |
| `data/sample/` | Sample inputs, rebuilt by `scripts/make_sample_data.py` |
| `docs/` | [Assumptions](docs/assumptions.md) and [scaling notes](docs/scaling.md) |

## Key decisions

- **Everything lands as text first**, so no value is lost in conversion.
- **One date format per country**, never guessed per row.
- **Member Name is the key**, as the spec says, because the files have no global ID. It is
  configurable, and names in several countries are reported. See
  [assumptions](docs/assumptions.md#2-member-key).
- **Age and Stale_Member use the business date**, so re-runs are reproducible.
- **Bad rows are quarantined with reasons**, never silently dropped.

## How AI was used

AI (Claude) was used to analyse the brief and sample files, propose the design, and draft
code and tests. Each step was reviewed, run and committed separately; the tests and the
end-to-end run on the sample files are the check on correctness.
