"""Command line: python -m skypoints --input data/sample --date 2026-12-08"""

import argparse
import json
from datetime import date
from pathlib import Path

from .pipeline import run


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run the SkyPoints member pipeline.")
    parser.add_argument("--input", type=Path, default=Path("data/sample"),
                        help="folder with the country .xlsx files")
    parser.add_argument("--redemptions", type=Path,
                        help="JSON redemption feed (default: <input>/redemptions.json)")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(),
                        help="business date, YYYY-MM-DD (default: today)")
    parser.add_argument("--out", type=Path, default=Path("out"), help="output folder")
    args = parser.parse_args(argv)

    redemptions = args.redemptions
    if redemptions is None and (args.input / "redemptions.json").exists():
        redemptions = args.input / "redemptions.json"

    summary = run(args.input, args.date, args.out, redemptions)
    print(json.dumps(summary, indent=2))
    print(f"Outputs written to {args.out}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
