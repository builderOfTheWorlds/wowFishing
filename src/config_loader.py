"""Load config.toml into a plain dict."""
import tomllib
from pathlib import Path

from src.logging_setup import log
import logging


def load_config(path: str | Path = "config.toml") -> dict:
    path = Path(path)
    try:
        with path.open("rb") as f:
            cfg = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log(logging.ERROR, "config_load_failed", path=str(path), error=str(exc))
        raise
    log(logging.INFO, "config_loaded", path=str(path))
    return cfg
