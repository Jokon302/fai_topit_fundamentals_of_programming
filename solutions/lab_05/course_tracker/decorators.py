"""Логирование и декораторы аудита операций для CourseTracker."""

from __future__ import annotations

import functools
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")

logger = logging.getLogger("course_tracker")
if not logger.handlers:
    logger.addHandler(logging.NullHandler())


def configure_logging(log_path: Path | None = None, level: int = logging.INFO) -> logging.Logger:
    """Настраивает файловое логирование работы приложения."""
    logger.setLevel(level)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        target = str(log_path.resolve())
        already_attached = any(
            isinstance(handler, logging.FileHandler) and handler.baseFilename == target
            for handler in logger.handlers
        )
        if not already_attached:
            handler = logging.FileHandler(log_path, encoding="utf-8")
            formatter = logging.Formatter(
                "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
    return logger


def log_operation(action_name: str | None = None) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Декоратор для записи времени выполнения и результата сервисной операции в журнал."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        op_title = action_name or func.__name__

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            started = time.perf_counter()
            logger.info("Старт операции: %s", op_title)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - started) * 1000
                logger.warning(
                    "Ошибка операции %s за %.2f мс: %s", op_title, elapsed_ms, exc
                )
                raise
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info("Успех операции %s за %.2f мс", op_title, elapsed_ms)
            return result

        return wrapper

    return decorator
