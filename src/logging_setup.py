"""Structured key=value logging with a TRACE level."""
import logging
import sys

TRACE = 5
logging.addLevelName(TRACE, "TRACE")


def setup_logging(level: str = "INFO", log_file: str | None = "logs/wowfishing.log") -> logging.Logger:
    logger = logging.getLogger("wowfishing")
    if logger.handlers:
        return logger
    fmt = logging.Formatter("%(asctime)s level=%(levelname)s %(message)s")
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(fmt)
    logger.addHandler(handler)
    if log_file:
        from logging.handlers import RotatingFileHandler
        from pathlib import Path
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    logger.setLevel(TRACE if level.upper() == "TRACE" else level.upper())
    return logger


def log(level: int, event: str, **fields) -> None:
    """Emit `event=... key=value` line. Never pass secrets."""
    logger = logging.getLogger("wowfishing")
    if not logger.isEnabledFor(level):
        return
    kv = " ".join(f"{k}={v!r}" if isinstance(v, str) else f"{k}={v}" for k, v in fields.items())
    logger.log(level, f"event={event} {kv}".strip())
