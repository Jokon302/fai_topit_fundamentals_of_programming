"""Иерархия исключений предметной области приложения CourseTracker."""

from __future__ import annotations


class CourseTrackerError(Exception):
    """Базовое исключение приложения CourseTracker."""


class ValidationError(CourseTrackerError):
    """Нарушение инварианта модели или некорректные входные данные."""


class NotFoundError(CourseTrackerError):
    """Запрошенный студент, лабораторная работа или попытка не найдены."""


class DuplicateError(CourseTrackerError):
    """Попытка зарегистрировать объект с уже существующим идентификатором."""


class StorageError(CourseTrackerError):
    """Ошибка чтения, разбора или сохранения файлов данных."""


class CommandError(CourseTrackerError):
    """Ошибка синтаксиса или аргументов консольной команды."""
