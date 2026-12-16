"""Исключения приложения CourseTracker."""


class CourseTrackerError(Exception):
    """Базовое исключение приложения."""


class ValidationError(CourseTrackerError):
    """Ошибка проверки данных или инвариантов модели."""


class NotFoundError(CourseTrackerError):
    """Запрошенный объект не найден."""


class DuplicateError(CourseTrackerError):
    """Попытка добавить запись с уже занятым id."""


class StorageError(CourseTrackerError):
    """Ошибка чтения или записи файлов."""


class CommandError(CourseTrackerError):
    """Некорректная команда или аргументы в консоли."""
