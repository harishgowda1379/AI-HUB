from __future__ import annotations

import logging
import sys
from contextvars import ContextVar

from loguru import logger

request_id_context: ContextVar[str | None] = ContextVar(
    "request_id_context", default=None
)


def current_request_id() -> str:
    return request_id_context.get() or "-"


def _patch_record(record: dict) -> None:
    record["extra"].setdefault("request_id", current_request_id())


class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        logger.opt(depth=6, exception=record.exc_info).log(level, record.getMessage())


def configure_logging(level: str) -> None:
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    logger.remove()
    logger.configure(patcher=_patch_record)
    logger.add(
        sys.stderr,
        level=level.upper(),
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level:<8} | "
            "request_id={extra[request_id]} | {name}:{function}:{line} - {message}"
        ),
        enqueue=True,
        backtrace=False,
        diagnose=False,
    )

