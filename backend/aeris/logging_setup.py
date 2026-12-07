"""Structured (JSON-lines) logging."""
import json
import logging
import sys
import time


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(record.created)),
             "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        extra = getattr(record, "ctx", None)
        if extra:
            d.update(extra)
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d)


def setup_logging(level: str = "INFO") -> None:
    root = logging.getLogger()
    if any(getattr(h, "_aeris", False) for h in root.handlers):
        return
    h = logging.StreamHandler(sys.stderr)
    h._aeris = True  # type: ignore[attr-defined]
    h.setFormatter(JsonFormatter())
    root.addHandler(h)
    try:
        from .config import get_settings
        fh = logging.FileHandler(get_settings().artifacts_dir / "aeris.log")
        fh._aeris = True  # type: ignore[attr-defined]
        fh.setFormatter(JsonFormatter())
        root.addHandler(fh)
    except OSError:
        pass
    root.setLevel(level)
