# How this project evolved

The solution was built in seven waves. Each wave started from a problem found in the
previous one: a wrong assumption, a logic gap or a missing case. This page is the map
of that history; the commit log has the detail.

## The waves at a glance

```mermaid
flowchart LR
    W1["<b>Wave 1</b><br/>Understand & set up<br/>commits 1–3"]
    W2["<b>Wave 2</b><br/>First full pipeline<br/>(per-country Excel input)<br/>commits 4–28"]
    W3["<b>Wave 3</b><br/>Correction: the input is<br/>one pipe-delimited file<br/>commits 29–42"]
    W4["<b>Wave 4</b><br/>Logic review:<br/>5 bugs fixed<br/>commits 43–47"]
    W5["<b>Wave 5</b><br/>Schema drift:<br/>extra / missing columns<br/>commits 48–50"]
    W6["<b>Wave 6</b><br/>Time-dependent columns:<br/>Age & Stale stay correct<br/>commits 52–55"]
    W7["<b>Wave 7</b><br/>Daily automation:<br/>Airflow DAG<br/>commits 58–63"]

    W1 --> W2
    W2 -- "re-read the brief:<br/>wrong input" --> W3
    W3 -- "edge-case review" --> W4
    W4 -- "what if the header<br/>changes?" --> W5
    W5 -- "what if a member stops<br/>appearing in files?" --> W6
    W6 -- "who runs this<br/>every day?" --> W7
```

| Wave | Problem being solved | Result | Tests at end |
|---|---|---|---|
| 1 | What is being asked, and what does the data look like? | Repo, CI, first data findings | 1 |
| 2 | Build all six deliverables end to end | Working pipeline in Python and Snowflake SQL | 38 |
| 3 | The pipeline read the wrong input | Rebuilt around the spec's flat file, Member ID key, 5 countries | 45 |
| 4 | Edge cases the rules did not cover | 5 logic errors fixed in Python and SQL | 50 |
| 5 | Files whose header changes | Extra columns load, only missing mandatory columns reject a file | 54 |
| 6 | Age and Stale_Member go out of date when stored | One definition, as-of date per layer, live views | 58 |
| 7 | The SQL had to be run by hand, one date at a time | Airflow DAG: per-date runs, waits for files, quality gate, retries, backfills, 1-day lookback for late batches | 72 |

```mermaid
xychart-beta
    title "Automated tests by wave"
    x-axis ["Wave 1", "Wave 2", "Wave 3", "Wave 4", "Wave 5", "Wave 6", "Wave 7"]
    y-axis "Tests" 0 --> 80
    bar [1, 38, 45, 50, 54, 58, 72]
```

---

## Wave 1: Understand the problem and set up (commits 1–3)

**Problem:** the brief describes a loyalty programme, two daily feeds, a field layout
table and six deliverables. Before writing code: what exactly is the input, and what is
wrong with the sample data?

**What was done**
- Read the brief and the sample data; listed the data issues (mixed country codes,
  DOB losing its leading zero, a header missing Post_Code, the Member Name "key").
- Chose the stack: Snowflake SQL as the production deliverable, Python for a local,
  testable, demo-able version.
- Set up the repo, packaging and CI (ruff + pytest on every push).

**Decision that later proved wrong:** the assessment email also attached three
per-country Excel files (AUS, USA, IND), and the first design treated them as the input.

---

## Wave 2: First full pipeline (commits 4–28)

**Problem:** deliver all six deliverables end to end, runnable and tested.

**What was built**

```mermaid
flowchart LR
    A[Excel per country] --> B[readers] --> C[staging<br/>Age, Stale] --> D[validation<br/>quarantine] --> E[routing<br/>latest wins] --> F[country tables]
    G[JSON feed] --> H[flatten] --> I[join to members]
```

- Snowflake DDL for raw, staging, quarantine, current and country tables.
- Python modules, one per stage, each with unit tests, plus an end-to-end test.
- Snowflake transformations: staging load, validation, MERGE + routing, JSON flatten,
  post-load checks.
- Kept the code simple: DuckDB was dropped in favour of plain pandas so there is only
  one SQL dialect to maintain (commit 4).

**Bug found along the way (commit 13):** pandas silently turned empty date cells back
into `NaT`; fixed by building frames from cleaned records.

**Limitation:** the per-country files have no global member ID and no Country column,
so the redemption join could never match and routing relied on file names.

---

## Wave 3: Correction, the input is one pipe-delimited file (commits 29–42)

**Problem:** re-reading the brief showed that the source system sends **one
pipe-delimited file a day for all countries** (`|H|` header, `|D|` details), with a
Country column. The Excel files are not mentioned in the brief at all. Wave 2 had
solved the wrong input.

**What changed**

| | Wave 2 | Wave 3 |
|---|---|---|
| Input | 3 Excel files, one per country | 1 pipe-delimited file, all countries |
| Country | from the file name | from the Country column, mapped to ISO-3 |
| Member key | Member Name | **Member ID** (names repeat); name reuse reported |
| Country tables | 3 | 5 (USA, India, Philippines, Canada, Australia) |
| "Latest record" | business date, then last flight | newest file, then later row |
| Dates | one format per country | one format per column, exactly 8 digits |
| Redemption join | never matched | matches Elena (223457) |

**Checks added for the issues visible in the sample**
- Header mapped by name, so the missing Post_Code does not shift columns.
- `AU` → AUS, `PHIL` → PHL; unknown codes quarantined.
- Unusual member ID lengths (22345, 2256) reported.
- Column loss between raw and staging (the brief's staging table lost Agent_Name).
- Field lengths, Is_Active, numeric post code; exit code 2 on quarantine.
- A day-2 sample file: Ravi moves India → USA, plus four bad rows.

**What stayed:** the layered design, the validation/quarantine approach, the redemption
flattening and most of the SQL structure. The correction was a change of input, not a
rewrite.

---

## Wave 4: Logic review, 5 bugs fixed (commits 43–47)

**Problem:** a line-by-line review of the rules against edge cases found five gaps.

| # | Bug | Effect before the fix | Fix |
|---|---|---|---|
| 1 | No future-date check | A future last flight gave negative days and `Stale_Member = N` | Dates after the business date are quarantined |
| 2 | `miles_redeemed: true` accepted | Counted as 1 mile (`bool` is an `int` in Python) | Booleans rejected; SQL accepts only JSON integers |
| 3 | Weak redemption checks | Blank partner accepted; a non-list `redemptions` skipped silently | Both rejected with a reason |
| 4 | SQL compared full stage paths | A folder name could decide which record is "newer" | Business date, then file base name, then row |
| 5 | Trailing pipe | A record ending in `\|` was quarantined | One trailing empty field tolerated, only when the count then matches |

**Principle confirmed:** record order comes from the **file name**, never from the time
the pipeline runs, so replaying an old file cannot overwrite newer data.

---

## Wave 5: Schema drift (commits 48–50)

**Problem:** what if the source changes the header? Before this wave, any unknown column
rejected the whole file, and the SQL silently ignored it, so the two versions disagreed.

```mermaid
flowchart TD
    H[File header] --> M{Mandatory columns<br/>present?<br/>Member_Name, Member_Id,<br/>Enrollment_Date}
    M -- no --> R[Reject this file only<br/>other files still load<br/>exit code 2]
    M -- yes --> X{Unknown columns?}
    X -- yes --> I[Ignore them, report<br/>UNKNOWN_HEADER_COLUMNS]
    X -- no --> L
    I --> L[Load the known columns]
    L --> O{Optional columns<br/>missing?}
    O -- yes --> N[Load as NULL, report]
    O -- no --> OK[Load]
```

Python and SQL now follow the same rule, and `14_dq_checks.sql` lists rejected files
and unknown columns.

---

## Wave 6: Time-dependent columns (commits 52–55)

**Problem:** Age and Stale_Member were calculated once, when a member's row loaded, and
then stored. A member who stops appearing in the files keeps those values forever:

```
16 Jan 2024  Ravi loads: last flight 10 Jan 2024 -> Stale_Member = N, Age = 38
             ... no new row for Ravi ...
16 Jan 2026  table still says N and 38; the truth is Y and 40
```

Switching to `CURRENT_DATE()` at load time would not help: the value is still stored
once and freezes the same way, and re-runs would stop being reproducible.

**Fix: store facts, calculate time-dependent values for an explicit date.**

```mermaid
flowchart LR
    F["Facts stored<br/>DOB, LAST_FLIGHT_DATE"] --> FN["MEMBER_AGE / STALE_FLAG<br/>(one definition)"]
    FN -- "business date" --> S["Staging<br/>record of that day"]
    FN -- "load date + AS_OF_DATE" --> T["Country tables"]
    FN -- "CURRENT_DATE()" --> V["V_TABLE_&lt;COUNTRY&gt;<br/>always correct today"]
```

- `age_on()` / `stale_on()` (Python) and `MEMBER_AGE()` / `STALE_FLAG()` (SQL) are the
  only definitions; changing 90 days to 120 is one edit.
- Python recalculates every current member as of the latest file date, or `--as-of`.
- Snowflake labels stored values with `AS_OF_DATE` and serves live values through views,
  instead of rewriting billions of rows every day.

---

## Wave 7: Daily automation (commits 58–63)

**Problem:** every daily SQL file started with a hand-edited `SET BUSINESS_DATE`, and the
files had to be run by hand, in order. Nothing waited for files to arrive, retried a
failure, or stopped the day when a data-quality check failed.

**What was added**
- `09_copy_raw.sql`: the daily `COPY INTO`, split out of the one-time setup in `01`.
- `airflow/dags/skypoints_daily.py`: one run per business date (`{{ ds }}`).

```mermaid
flowchart LR
    C[copy_raw] --> W1[wait_for_members] & W2[wait_for_redemptions]
    W1 & W2 --> L[load_staging] --> V[validate] --> R[route_members] --> X[redemptions] --> G{dq_gate}
    G -- all checks pass --> D[dq_report]
    G -- any check fails --> F[run fails: retry + alert]
```

- The SQL files still run by hand in a worksheet; a small helper swaps their
  `SET BUSINESS_DATE` line for Airflow's run date.
- `max_active_runs=1` and `depends_on_past=True`: days run one at a time, in order, so
  "latest record wins" always sees them in sequence.
- Every step is idempotent, so retries and backfills are safe.
- **1-day lookback** (commit 62): testing several batches in one day showed that a batch
  arriving after its day's run would wait for a manual rerun. Each transformation task
  now runs for the previous business date and then the run date, so late batches are
  picked up by the next run.
- The DAG was loaded and its SQL rendered with real Airflow 2.10; CI tests the
  templating, and the DAG test runs wherever Airflow is installed.

---

## How AI was used

AI (Claude) drafted the design, code, tests and SQL in each wave. Every wave was then
reviewed against the brief and the data, and the review is what drove the next wave:

- **Wave 3** came from checking the first design against the brief and finding that it
  answered the wrong input.
- **Wave 4** came from reviewing the rules line by line for edge cases.
- **Wave 5** came from asking what happens when the source changes its header.
- **Wave 6** came from asking what happens to a member who stops appearing in the files.
- **Wave 7** came from asking who runs the pipeline every day, and what happens when a
  step fails.

Each change was run, tested and committed on its own, so the history shows both what the
AI produced and where it was corrected.
