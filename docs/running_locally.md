# Running the pipeline locally

Everything here runs on a laptop with **no Snowflake and no Airflow**. Commands are for
**Windows PowerShell** (VS Code's terminal: press **Ctrl + `**); Mac/Linux differences
are noted in comments.

---

## 1. Prerequisites

```powershell
python --version      # must be 3.11 or newer
git --version
```

If Python is missing, install it from python.org and tick **"Add python.exe to PATH"**,
then reopen VS Code.

---

## 2. First-time setup

If another project's virtual environment is active (the prompt starts with `(.venv)`
inside a different folder), switch it off first:

```powershell
deactivate
```

Download the project and create its own environment:

```powershell
cd $HOME
git clone https://github.com/shivam210014/skypoints-loyalty-pipeline.git
cd skypoints-loyalty-pipeline

python -m venv .venv
.\.venv\Scripts\Activate.ps1          # Mac/Linux: source .venv/bin/activate
```

If PowerShell says *"running scripts is disabled on this system"*:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

The prompt should now read `(.venv) PS C:\Users\<you>\skypoints-loyalty-pipeline>`.

Install the project and its tools:

```powershell
pip install -e ".[dev]"
```

`pyproject.toml` defines what this installs:

| Part | Installs | Why |
|---|---|---|
| `.` | the `skypoints` package from `src/` | so `python -m skypoints` works |
| `-e` | in editable mode | code edits take effect without reinstalling |
| `dependencies` | pandas, pyyaml | needed to run the pipeline |
| `[dev]` | pytest, ruff | needed to test and lint |

A `[notice] A new release of pip is available` message is harmless.

---

## 3. Every time you open a new terminal

```powershell
cd $HOME\skypoints-loyalty-pipeline
.\.venv\Scripts\Activate.ps1          # Mac/Linux: source .venv/bin/activate
```

---

## 4. Run the tests

```powershell
pytest                              # expect: 71 passed, 1 skipped
pytest -v                           # every test name with PASSED / FAILED
pytest tests/test_routing.py -v     # one file
pytest -k ravi -v                   # only tests whose name contains "ravi"
ruff check .                        # code style, same as CI
```

The skipped test loads the Airflow DAG; it runs only where Airflow is installed.

---

## 5. Run the pipeline

Start clean, because `out/member_current.pkl` keeps the previous run's members (like a
real daily pipeline remembering yesterday):

```powershell
Remove-Item -Recurse -Force out -ErrorAction SilentlyContinue    # Mac/Linux: rm -rf out
python -m skypoints --input data/sample
echo $LASTEXITCODE                                                 # Mac/Linux: echo $?
```

Expected summary (abridged):

| Field | Value | Meaning |
|---|---|---|
| `rows_read` / `rows_valid` / `rows_quarantined` | 10 / 6 / 4 | counts always add up |
| `quarantine_reasons` | missing member ID, month 13, country `XYZ`, DOB `3051985` | one row each |
| `unusual_member_ids` | `22345`, `2256` | flagged, still loaded |
| `members_current` | 5 | Ravi's day-1 row replaced by day 2 |
| `country_tables` | USA 2, India 0, Philippines 1, Canada 1, Australia 1 | Ravi moved to the USA |
| `redemptions_unmatched` | 0 | both redemptions match Elena |
| exit code | `2` | rows were quarantined, so a scheduler would alert |

Options:

```powershell
python -m skypoints --input data/sample --as-of 2026-01-16   # Age/Stale as of another date
python -m skypoints --help
```

---

## 6. Look at the outputs

Every layer is written to `out/` as CSV (open in VS Code, or in Excel from
`C:\Users\<you>\skypoints-loyalty-pipeline\out\`):

| File | What to look at |
|---|---|
| `raw_member.csv` | values exactly as received: DOB still `03051985` |
| `stg_member.csv` | typed dates, `AU` → `AUS`, Age, Stale_Member |
| `member_quarantine.csv` | the rejected rows and every reason |
| `member_current.csv` | one row per member; Ravi in the USA |
| `table_usa.csv` … `table_australia.csv` | the country tables; `table_india.csv` is empty |
| `redemption_flat.csv` | transactions joined to Elena, `member_found = True` |

In the terminal:

```powershell
Import-Csv out\table_usa.csv | Format-Table member_name, member_id, country, country_code, age, stale_member
# Mac/Linux: column -s, -t < out/table_usa.csv
```

Tip: the VS Code extensions **Rainbow CSV** or **Excel Viewer** make CSVs easier to read.

`out/`, `.venv/` and `.pytest_cache/` are in `.gitignore`, so they are never committed.

---

## 7. Demo script (about 7 minutes)

### Step 1: Day 1 only, the brief's sample

```powershell
Remove-Item -Recurse -Force out, demo -ErrorAction SilentlyContinue
mkdir demo | Out-Null
Copy-Item data\sample\SKYPOINTS_MEMBERS_20240115_00000000.txt, data\sample\redemptions.json demo\
python -m skypoints --input demo
```

Five members, five country tables; `AU` and `PHIL` mapped; missing Post_Code reported;
short IDs flagged; both redemptions join to Elena.

### Step 2: Day 2 arrives: a move and bad rows

```powershell
Copy-Item data\sample\SKYPOINTS_MEMBERS_20240116_00000000.txt demo\
python -m skypoints --input demo
Import-Csv out\member_quarantine.csv | Format-Table member_name, errors
```

Ravi moves India → USA (newer file wins); four rows quarantined with reasons; exit code 2.

### Step 3: Two years later, with no new files

```powershell
python -m skypoints --input demo --as-of 2026-01-16
Import-Csv out\table_usa.csv | Format-Table member_name, last_flight_date, age, stale_member, as_of_date
```

Ravi becomes stale and 40: Age and Stale depend on the date (Snowflake's `V_TABLE_`
views do this with today's date).

### Step 4: The source adds a column

```powershell
@"
|H|Member_Name|Member_Id|Enrollment_Date|Last_Flight_Date|Tier_Code|Agent_Name|State|Country|DOB|Is_Active|Member_Type
|D|Vikas|900001|20220101|20220615|SLV|Sam|KA|IND|12011998|A|I
"@ | Set-Content demo\SKYPOINTS_MEMBERS_20240117_00000000.txt
python -m skypoints --input demo
```

The unknown column is ignored and reported; Vikas lands in India. Only a missing
mandatory column would reject a file.

### Step 5: Tests and history

```powershell
pytest -v tests/test_pipeline.py
```

Then show the repo's **Actions** tab (CI on every push) and `docs/evolution.md`.

Clean up afterwards:

```powershell
Remove-Item -Recurse -Force out, demo
```

---

## 8. Git: getting updates and saving changes

### Get the latest code from GitHub

```powershell
git pull
```

### Save and upload your own changes

```powershell
git status                          # what changed
git diff                            # the exact changes
git add .                           # stage everything changed (or: git add path\to\file)
git commit -m "docs: explain the demo steps"
git push
```

Commit messages in this repo follow the pattern `type: what changed`, e.g. `feat:`,
`fix:`, `test:`, `docs:`, `refactor:`.

### First time on a new machine

```powershell
git config --global user.name "shivam210014"
git config --global user.email "<your GitHub email or noreply address>"
```

On the first `git push`, Windows opens a browser window to sign in to GitHub (Git
Credential Manager); after that it is remembered.

### If `git pull` refuses because you changed files locally

```powershell
git stash        # put your local changes aside
git pull         # get the latest
git stash pop    # bring your changes back on top
```

### Useful checks

```powershell
git log --oneline -10     # last 10 commits
git branch                # current branch (* main)
git remote -v             # where push/pull go
```

---

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `python` not found | use `py`, or reinstall Python with "Add to PATH" |
| `running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `No module named skypoints` | the venv is not active: run `.\.venv\Scripts\Activate.ps1` |
| results look doubled or old | delete `out/` and run again |
| `No member files in ...` | names must be `SKYPOINTS_MEMBERS_YYYYMMDD_HHMMSSTT.txt` |
| `git push` rejected | run `git pull` first, then push again |
