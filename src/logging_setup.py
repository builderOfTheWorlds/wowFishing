"""Structured key=value logging with a TRACE level."""
import logging
import sys

TRACE = 5
logging.addLevelName(TRACE, "TRACE")


def setup_logging(level: str = "INFO", log_file: str | None = "logs/wowfishing.log",
                  friendly: bool = False) -> logging.Logger:
    """Console + rotating file logging.

    friendly=True prints plain-English sentences on the console (see src.console) and writes the
    full structured log to the file at DEBUG or finer, so support has the detail without the noise.
    """
    logger = logging.getLogger("wowfishing")
    if logger.handlers:
        return logger
    fmt = logging.Formatter("%(asctime)s level=%(levelname)s %(message)s")
    wanted = TRACE if level.upper() == "TRACE" else logging.getLevelName(level.upper())
    if friendly:
        from src.console import FriendlyHandler
        logger.addHandler(FriendlyHandler())
    else:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    if log_file:
        from logging.handlers import RotatingFileHandler
        from pathlib import Path
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        if friendly:
            fh.setLevel(min(wanted, logging.DEBUG))
        logger.addHandler(fh)
    logger.setLevel(min(wanted, logging.DEBUG) if friendly else wanted)
    return logger


def log(level: int, event: str, **fields) -> None:
    """Emit `event=... key=value` line. Never pass secrets."""
    logger = logging.getLogger("wowfishing")
    if not logger.isEnabledFor(level):
        return
    kv = " ".join(f"{k}={v!r}" if isinstance(v, str) else f"{k}={v}" for k, v in fields.items())
    logger.log(level, f"event={event} {kv}".strip(), extra={"event": event, "fields": fields})
