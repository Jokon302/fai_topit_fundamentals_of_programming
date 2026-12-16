"""Атомарное сохранение состояния, импорт и экспорт данных в JSON и CSV."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from course_tracker.exceptions import CourseTrackerError, StorageError
from course_tracker.models import Course, Student, Submission


def atomic_write_text(path: Path, content: str, encoding: str = "utf-8") -> None:
    """Атомарно записывает текст на диск через временный файл и os.replace."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StorageError(f"Не удалось создать каталог {path.parent}: {exc}") from exc

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding=encoding,
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, path)
    except OSError as exc:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise StorageError(f"Ошибка записи файла {path}: {exc}") from exc


def save_state(course: Course, path: Path) -> None:
    """Атомарно сохраняет состояние курса в JSON-файл."""
    try:
        payload = json.dumps(course.to_dict(), ensure_ascii=False, indent=2)
    except (TypeError, ValueError) as exc:
        raise StorageError(f"Не удалось сериализовать состояние курса: {exc}") from exc
    atomic_write_text(path, payload, encoding="utf-8")


def load_state(path: Path) -> Course:
    """Загружает состояние курса из JSON-файла или создает пустой курс, если файла нет."""
    if not path.exists():
        return Course()
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            raise StorageError("Корневой элемент файла состояния должен быть JSON-объектом")
        return Course.from_dict(data)
    except StorageError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError, CourseTrackerError) as exc:
        raise StorageError(f"Ошибка загрузки состояния из {path}: {exc}") from exc


def export_report_json(report_data: dict[str, Any], path: Path) -> None:
    """Атомарно экспортирует сводный отчет курса в JSON."""
    try:
        payload = json.dumps(report_data, ensure_ascii=False, indent=2)
    except (TypeError, ValueError) as exc:
        raise StorageError(f"Ошибка сериализации JSON-отчета: {exc}") from exc
    atomic_write_text(path, payload, encoding="utf-8")


def export_students_csv(rows: Iterable[dict[str, Any]], path: Path) -> None:
    """Атомарно экспортирует сводную таблицу студентов в CSV."""
    fieldnames = [
        "student_id",
        "full_name",
        "group",
        "active",
        "attempts",
        "completed",
        "total_labs",
        "best_average",
        "mean_score",
    ]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    atomic_write_text(path, buffer.getvalue(), encoding="utf-8-sig")


def import_students_csv(
    path: Path, add_student_fn: Callable[[Student], Any]
) -> tuple[int, list[str]]:
    """Импортирует студентов из CSV, пропуская некорректные строки с пояснением причин."""
    if not path.exists():
        raise StorageError(f"Файл импорта не найден: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(f"Не удалось прочитать файл {path}: {exc}") from exc

    reader = csv.DictReader(io.StringIO(raw_text))
    required = {"student_id", "full_name", "group"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise StorageError(
            "CSV-файл студентов должен содержать колонки: student_id, full_name, group"
        )

    accepted = 0
    errors: list[str] = []
    for row_num, row in enumerate(reader, start=2):
        try:
            active_raw = (row.get("is_active") or "true").strip().lower()
            if active_raw in {"true", "1", "yes", "да", ""}:
                is_active = True
            elif active_raw in {"false", "0", "no", "нет"}:
                is_active = False
            else:
                raise ValueError(f"некорректный флаг is_active={active_raw!r}")

            student = Student(
                student_id=(row.get("student_id") or "").strip(),
                full_name=(row.get("full_name") or "").strip(),
                group=(row.get("group") or "").strip(),
                is_active=is_active,
            )
            add_student_fn(student)
            accepted += 1
        except (CourseTrackerError, ValueError) as exc:
            errors.append(f"Строка {row_num}: {exc}")

    return accepted, errors


def import_submissions_csv(
    path: Path, record_submission_fn: Callable[..., Submission]
) -> tuple[int, list[str]]:
    """Импортирует попытки сдачи из CSV, продолжая обработку при ошибках отдельных строк."""
    if not path.exists():
        raise StorageError(f"Файл импорта не найден: {path}")

    try:
        raw_text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(f"Не удалось прочитать файл {path}: {exc}") from exc

    reader = csv.DictReader(io.StringIO(raw_text))
    required = {"student_id", "laboratory_id", "score"}
    if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
        raise StorageError(
            "CSV-файл попыток должен содержать колонки: student_id, laboratory_id, score"
        )

    accepted = 0
    errors: list[str] = []
    for row_num, row in enumerate(reader, start=2):
        try:
            score_raw = (row.get("score") or "").strip()
            if not score_raw:
                raise ValueError("пустое значение score")
            score = float(score_raw)
            status_raw = (row.get("status") or "submitted").strip().lower() or "submitted"
            record_submission_fn(
                student_id=(row.get("student_id") or "").strip(),
                laboratory_id=(row.get("laboratory_id") or "").strip(),
                score=score,
                comment=(row.get("comment") or "").strip(),
                status=status_raw,
            )
            accepted += 1
        except (CourseTrackerError, ValueError) as exc:
            errors.append(f"Строка {row_num}: {exc}")

    return accepted, errors
