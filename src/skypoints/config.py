"""Load and check config/countries.yaml."""

from fnmatch import fnmatch
from pathlib import Path

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "config" / "countries.yaml"
REQUIRED_KEYS = ("target_table", "file_pattern", "format", "date_format", "columns")


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    with open(path) as f:
        cfg = yaml.safe_load(f)
    for code, country in cfg["countries"].items():
        missing = [key for key in REQUIRED_KEYS if key not in country]
        if missing:
            raise ValueError(f"Country {code} is missing config keys: {missing}")
    return cfg


def country_for_file(path: Path, cfg: dict) -> str | None:
    """Return the country whose file_pattern matches the file name, if any."""
    for code, country in cfg["countries"].items():
        if fnmatch(Path(path).name, country["file_pattern"]):
            return code
    return None
