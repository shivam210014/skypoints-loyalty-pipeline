"""Command line: python -m skypoints --input data/sample"""

import argparse
import json
from datetime import date
from pathlib import Path

from .pipeline import run


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the SkyPoints member pipeline.")
    parser.add_argument("--input", type=Path, default=Path("data/sample"),
                        help="folder with SKYPOINTS_MEMBERS_<YYYYMMDD>_<HHMMSSTT>.txt files")
    parser.add_argument("--redemptions", type=Path,
                        help="JSON redemption feed (default: <input>/redemptions.json)")
    parser.add_argument("--out", type=Path, default=Path("out"), help="output folder")
    parser.add_argument("--as-of", type=date.fromisoformat, default=None,
                        help="date for Age/Stale_Member in the country tables, YYYY-MM-DD "
                             "(default: the latest file's business date)")
    args = parser.parse_args(argv)

    redemptions = args.redemptions
    if redemptions is None and (args.input / "redemptions.json").exists():
        redemptions = args.input / "redemptions.json"

    summary = run(args.input, args.out, redemptions, as_of=args.as_of)
    print(json.dumps(summary, indent=2))
    print(f"Outputs written to {args.out}/")
    # Non-zero exit when rows or files were rejected, so a scheduler can alert on it.
    return 2 if summary["rows_quarantined"] or summary["files_rejected"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
