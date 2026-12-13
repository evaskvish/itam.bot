"""Request-only JSON logging without headers, query strings, bodies or identities."""

import json
import logging
from datetime import UTC, datetime


class RequestFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": record.levelname,
                "event": record.getMessage(),
                **{
                    name: getattr(record, name)
                    for name in ("request_id", "method", "route", "status", "duration_ms")
                    if hasattr(record, name)
                },
            },
            ensure_ascii=False,
        )


def configure_requests() -> logging.Logger:
    logger = logging.getLogger("itam.requests")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(RequestFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
