"""Run the whole pipeline over the member files in a folder."""

from datetime import date
from pathlib import Path

import pandas as pd

from .config import load_config
from .flatfile import read_member_file
from .redemptions import flatten, join_members, load_documents
from .reports import column_loss, names_with_several_ids, unusual_member_ids
from .routing import merge_current, refresh_derived, split_by_country
from .staging import to_staging
from .validation import validate


def run(input_dir: Path, out_dir: Path, redemptions_path: Path | None = None,
        cfg: dict | None = None, as_of: date | None = None) -> dict:
    """as_of: the date Age and Stale_Member are calculated for in MEMBER_CURRENT and the
    country tables. Defaults to the latest file's business date, so a re-run gives the
    same answer; pass a date (e.g. today) to see the members as of that day."""
    cfg = cfg or load_config()
    key = cfg["member_key"]
    input_dir, out_dir = Path(input_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. RAW: every member file, oldest first (the name carries YYYYMMDD_HHMMSSTT)
    files = sorted(input_dir.glob(cfg["feed"]["file_pattern"]))
    if not files:
        raise FileNotFoundError(f"No member files in {input_dir}")
    frames, file_issues, files_rejected = [], {}, {}
    for path in files:
        try:
            rows, issues = read_member_file(path, cfg)
        except ValueError as err:
            # Unloadable file (no header, missing mandatory column): skip it, keep going
            files_rejected[path.name] = str(err)
            continue
        frames.append(rows)
        if issues:
            file_issues[path.name] = issues
    if not frames:
        raise ValueError(f"No member file could be loaded: {files_rejected}")
    raw = pd.concat(frames, ignore_index=True)

    # 2-3. STAGING + validation
    staged = to_staging(raw, cfg)
    valid, quarantine = validate(staged, key, cfg["feed"]["field_lengths"])

    # 4. MEMBER_CURRENT: merged into the previous run's snapshot
    current_path = out_dir / "member_current.pkl"
    previous = pd.read_pickle(current_path) if current_path.exists() else None
    current = merge_current(previous, valid, key)
    current.to_pickle(current_path)

    # Age and Stale_Member for every member, not only those in today's files
    as_of = as_of or max(raw["business_date"])
    current = refresh_derived(current, as_of)

    # 5. Country tables
    tables = split_by_country(current, cfg)

    # 6. Redemptions
    flat = rejects = enriched = None
    if redemptions_path:
        flat, rejects = flatten(load_documents(redemptions_path))
        enriched = join_members(flat, current)

    # Write every layer as CSV for inspection
    raw.drop(columns="errors").to_csv(out_dir / "raw_member.csv", index=False)
    staged.drop(columns="errors").to_csv(out_dir / "stg_member.csv", index=False)
    quarantine.to_csv(out_dir / "member_quarantine.csv", index=False)
    current.to_csv(out_dir / "member_current.csv", index=False)
    for table, df in tables.items():
        df.to_csv(out_dir / f"{table.lower()}.csv", index=False)
    if enriched is not None:
        enriched.to_csv(out_dir / "redemption_flat.csv", index=False)
        rejects.to_csv(out_dir / "redemption_rejects.csv", index=False)

    return {
        "files": [p.name for p in files],
        "file_issues": file_issues,
        "files_rejected": files_rejected,
        "rows_read": len(raw),
        "rows_valid": len(valid),
        "rows_quarantined": len(quarantine),
        "quarantine_reasons": quarantine["errors"].value_counts().to_dict(),
        "names_with_several_ids": names_with_several_ids(valid),
        "unusual_member_ids": unusual_member_ids(valid),
        "column_loss_raw_to_staging": column_loss(raw, staged),
        "members_current": len(current),
        "as_of_date": as_of.isoformat(),
        "country_tables": {table: len(df) for table, df in tables.items()},
        "redemptions": 0 if flat is None else len(flat),
        "redemptions_rejected": 0 if rejects is None else len(rejects),
        "redemptions_unmatched": 0 if enriched is None else int((~enriched["member_found"]).sum()),
    }
