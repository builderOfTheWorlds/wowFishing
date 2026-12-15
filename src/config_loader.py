"""Load config.toml into a plain dict."""
import tomllib
from pathlib import Path

from src.logging_setup import log
import logging


def _merge(base: dict, over: dict) -> dict:
    for key, val in over.items():
        if isinstance(val, dict) and isinstance(base.get(key), dict):
            _merge(base[key], val)
        else:
            base[key] = val
    return base


def load_config(path: str | Path = "config.toml") -> dict:
    """Load config.toml, deep-merged with git-ignored per-machine config.local.toml if present."""
    path = Path(path)
    local = path.with_name(path.stem + ".local" + path.suffix)
    try:
        with path.open("rb") as f:
            cfg = tomllib.load(f)
        if local.exists():
            with local.open("rb") as f:
                _merge(cfg, tomllib.load(f))
            log(logging.INFO, "config_local_override_applied", path=str(local))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        log(logging.ERROR, "config_load_failed", path=str(path), error=str(exc))
        raise
    log(logging.INFO, "config_loaded", path=str(path))
    return cfg
