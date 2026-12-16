"""Настройка логирования и декоратор записи операций."""

import functools
import logging
import time
from collections.abc import Callable
from pathlib import Path

logger = logging.getLogger("course_tracker")
if not logger.handlers:
    logger.addHandler(logging.NullHandler())


def configure_logging(log_path: Path | None = None, level: int = logging.INFO) -> logging.Logger:
    """Настраивает логирование работы приложения в файл."""
    logger.setLevel(level)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        target = str(log_path.resolve())
        has_handler = any(
            isinstance(h, logging.FileHandler) and h.baseFilename == target
            for h in logger.handlers
        )
        if not has_handler:
            handler = logging.FileHandler(log_path, encoding="utf-8")
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                )
            )
            logger.addHandler(handler)
    return logger


def log_operation(action_name: str | None = None) -> Callable:
    """Декоратор: пишет в лог время выполнения и итог вызова функции."""

    def decorator(func: Callable) -> Callable:
        op_name = action_name or func.__name__

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            started = time.perf_counter()
            logger.info("Старт операции: %s", op_name)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                ms = (time.perf_counter() - started) * 1000
                logger.warning("Ошибка операции %s за %.2f мс: %s", op_name, ms, exc)
                raise
            ms = (time.perf_counter() - started) * 1000
            logger.info("Успех операции %s за %.2f мс", op_name, ms)
            return result

        return wrapper

    return decorator
