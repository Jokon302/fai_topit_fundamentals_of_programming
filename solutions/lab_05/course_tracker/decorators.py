"""Логирование и декоратор для операций курса."""

import functools
import logging
from pathlib import Path

logger = logging.getLogger("course_tracker")
if not logger.handlers:
    logger.addHandler(logging.NullHandler())


def configure_logging(log_path: Path) -> None:
    """Включает запись логов в файл."""
    logger.setLevel(logging.INFO)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    target = str(log_path.resolve())
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and handler.baseFilename == target:
            return

    handler = logging.FileHandler(log_path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)


def log_operation(action_name: str):
    """Записывает в лог запуск, успех или ошибку метода."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            logger.info("Старт: %s", action_name)
            try:
                result = func(*args, **kwargs)
            except Exception as exc:
                logger.warning("Ошибка %s: %s", action_name, exc)
                raise
            logger.info("Готово: %s", action_name)
            return result

        return wrapper

    return decorator
