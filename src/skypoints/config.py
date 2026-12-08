"""Load and check config/countries.yaml."""

from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "countries.yaml"
REQUIRED_TOP_LEVEL = ("member_key", "null_tokens", "country_aliases", "countries", "feed")


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    with open(path) as f:
        cfg = yaml.safe_load(f)
    missing = [key for key in REQUIRED_TOP_LEVEL if key not in cfg]
    if missing:
        raise ValueError(f"Config is missing keys: {missing}")
    for code, country in cfg["countries"].items():
        if "target_table" not in country:
            raise ValueError(f"Country {code} has no target_table")
    unmapped = set(cfg["country_aliases"].values()) - set(cfg["countries"])
    if unmapped:
        raise ValueError(f"Aliases point to countries with no target table: {unmapped}")
    return cfg
