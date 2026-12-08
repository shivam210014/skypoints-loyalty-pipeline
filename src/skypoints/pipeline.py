"""Run the whole pipeline for one business date."""

from datetime import date
from pathlib import Path

import pandas as pd

from .config import country_for_file, load_config
from .readers import read_member_file
from .redemptions import flatten, join_members, load_documents
from .routing import merge_current, split_by_country
from .staging import to_staging
from .validation import names_in_several_countries, validate


def run(input_dir: Path, business_date: date, out_dir: Path,
        redemptions_path: Path | None = None, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    key = cfg["member_key"]
    input_dir, out_dir = Path(input_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. RAW: every country file found in the input folder
    raw_frames = []
    for path in sorted(input_dir.glob("*.xlsx")):
        country = country_for_file(path, cfg)
        if country:
            raw_frames.append(read_member_file(path, country, cfg))
    if not raw_frames:
        raise FileNotFoundError(f"No country files found in {input_dir}")
    raw = pd.concat(raw_frames, ignore_index=True)

    # 2-3. STAGING + validation
    staged = to_staging(raw, cfg, business_date)
    valid, quarantine = validate(staged, key)

    # 4. MEMBER_CURRENT: today's rows merged into the previous run's snapshot
    current_path = out_dir / "member_current.pkl"
    previous = pd.read_pickle(current_path) if current_path.exists() else None
    current = merge_current(previous, valid, key)
    current.to_pickle(current_path)

    # 5. Country tables
    tables = split_by_country(current, cfg)

    # 6. Redemptions
    flat = rejects = enriched = None
    if redemptions_path:
        flat, rejects = flatten(load_documents(redemptions_path))
        enriched = join_members(flat, current)

    # Write everything as CSV for inspection
    raw.to_csv(out_dir / "raw_member.csv", index=False)
    staged.drop(columns="errors").to_csv(out_dir / "stg_member.csv", index=False)
    quarantine.to_csv(out_dir / "member_quarantine.csv", index=False)
    current.to_csv(out_dir / "member_current.csv", index=False)
    for table, df in tables.items():
        df.to_csv(out_dir / f"{table.lower()}.csv", index=False)
    multi = names_in_several_countries(valid, key)
    multi.to_csv(out_dir / "names_in_several_countries.csv", index=False)
    if enriched is not None:
        enriched.to_csv(out_dir / "redemption_flat.csv", index=False)
        rejects.to_csv(out_dir / "redemption_rejects.csv", index=False)

    return {
        "rows_read": len(raw),
        "rows_valid": len(valid),
        "rows_quarantined": len(quarantine),
        "members_current": len(current),
        "country_tables": {table: len(df) for table, df in tables.items()},
        "names_in_several_countries": multi[key].tolist(),
        "redemptions": 0 if flat is None else len(flat),
        "redemptions_rejected": 0 if rejects is None else len(rejects),
        "redemptions_unmatched": 0 if enriched is None else int((~enriched["member_found"]).sum()),
    }
