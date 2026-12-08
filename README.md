# SkyPoints Loyalty Pipeline

Data pipeline for the SkyPoints airline loyalty program (Incubyte Data Engineer assessment).

It ingests per-country member profile files and a partner-airline JSON redemption feed,
validates them, derives `Age` and `Stale_Member`, and routes each member to a
country-specific table using a **latest record wins** rule when a member moves country.

> Status: work in progress, built stage by stage. See the commit history.

## Architecture

```
country files ─► RAW_MEMBER (all text + file lineage)
              ─► STG_MEMBER (typed, Age, Stale_Member) ─► MEMBER_QUARANTINE (row + reason)
              ─► MEMBER_CURRENT (MERGE, latest record wins)
              ─► TABLE_<COUNTRY> (generated from config/countries.yaml)

JSON feed     ─► RAW_REDEMPTION (VARIANT) ─► REDEMPTION_FLAT (one row per txn)
                                              └─ LEFT JOIN MEMBER_CURRENT
```

- **Snowflake SQL** (`sql/snowflake/`) is the production path: `COPY INTO`, `LATERAL FLATTEN`,
  `MERGE` + `QUALIFY`, streams and tasks.
- **Python + DuckDB** (`src/skypoints/`, `sql/duckdb/`) runs the same logic locally so the
  pipeline can be demoed and tested without a Snowflake account.

## Repository layout

| Path | Purpose |
|---|---|
| `config/` | Per-country source configs (file type, column mapping, date format) |
| `sql/snowflake/` | Snowflake DDL and transformations (the deliverable) |
| `sql/duckdb/` | Local equivalents used by the demo and tests |
| `src/skypoints/` | Python pipeline: readers, validation, orchestration |
| `tests/` | pytest suite and fixtures |
| `docs/` | Assumptions and design decisions |

## Running locally

Requires Python 3.11+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Assumptions

See [docs/assumptions.md](docs/assumptions.md).
