"""Сохранение состояния в JSON, импорт и экспорт CSV."""

import csv
import json
import os
from collections.abc import Callable, Iterable
from datetime import date, datetime
from pathlib import Path

from course_tracker.exceptions import CourseTrackerError, StorageError
from course_tracker.models import Course, LaboratoryWork, Student, Submission, normalize_tags


def _atomic_write(path: Path, write_fn: Callable, encoding: str = "utf-8") -> None:
    """Пишет данные во временный файл в той же папке и заменяет целевой через os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp")
    try:
        with tmp_path.open("w", encoding=encoding, newline="") as file:
            write_fn(file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp_path, path)
    except OSError as exc:
        tmp_path.unlink(missing_ok=True)
        raise StorageError(f"Ошибка записи файла {path}: {exc}") from exc


def save_state(course: Course, path: Path) -> None:
    data = {
        "title": course.title,
        "students": [
            {
                "student_id": s.student_id,
                "full_name": s.full_name,
                "group": s.group,
                "registered_at": s.registered_at.isoformat(),
                "is_active": s.is_active,
            }
            for s in course.students.values()
        ],
        "labs": [
            {
                "laboratory_id": lab.laboratory_id,
                "title": lab.title,
                "description": lab.description,
                "max_score": lab.max_score,
                "deadline": lab.deadline.isoformat() if lab.deadline else None,
                "tags": sorted(lab.tags),
            }
            for lab in course.labs.values()
        ],
        "submissions": [
            {
                "student_id": sub.student_id,
                "laboratory_id": sub.laboratory_id,
                "attempt": sub.attempt,
                "score": sub.score,
                "submitted_at": sub.submitted_at.isoformat(),
                "comment": sub.comment,
                "status": sub.status,
            }
            for sub in course.submissions
        ],
    }
    _atomic_write(path, lambda f: json.dump(data, f, ensure_ascii=False, indent=2))


def load_state(path: Path) -> Course:
    if not path.exists():
        return Course()
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise StorageError("Неверный формат файла состояния")

        course = Course(title=data.get("title", "Основы программирования"))
        for row in data.get("students", []):
            course.add_student(
                Student(
                    student_id=row["student_id"],
                    full_name=row["full_name"],
                    group=row["group"],
                    registered_at=datetime.fromisoformat(row["registered_at"]),
                    is_active=bool(row.get("is_active", True)),
                )
            )
        for row in data.get("labs", []):
            dl = row.get("deadline")
            course.add_lab(
                LaboratoryWork(
                    laboratory_id=row["laboratory_id"],
                    title=row["title"],
                    description=row.get("description", ""),
                    max_score=float(row.get("max_score", 100.0)),
                    deadline=date.fromisoformat(dl) if dl else None,
                    tags=normalize_tags(row.get("tags", ())),
                )
            )
        for row in data.get("submissions", []):
            lab = course.get_lab(row["laboratory_id"])
            course.add_existing_submission(
                Submission(
                    student_id=row["student_id"],
                    laboratory_id=row["laboratory_id"],
                    attempt=int(row["attempt"]),
                    score=float(row["score"]),
                    submitted_at=datetime.fromisoformat(row["submitted_at"]),
                    comment=row.get("comment", ""),
                    status=row.get("status", "submitted"),
                    max_score=lab.max_score,
                )
            )
        return course
    except StorageError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError, CourseTrackerError) as exc:
        raise StorageError(f"Ошибка загрузки {path}: {exc}") from exc


def export_report_json(report_data: dict, path: Path) -> None:
    _atomic_write(path, lambda f: json.dump(report_data, f, ensure_ascii=False, indent=2))


def export_students_csv(rows: Iterable[dict], path: Path) -> None:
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

    def write_csv(file) -> None:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    _atomic_write(path, write_csv, encoding="utf-8-sig")


def import_students_csv(path: Path, add_student_fn: Callable[[Student], Student]) -> tuple[int, list[str]]:
    if not path.exists():
        raise StorageError(f"Файл не найден: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {"student_id", "full_name", "group"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise StorageError("В CSV студентов нужны колонки: student_id, full_name, group")

            accepted = 0
            errors: list[str] = []
            for row_num, row in enumerate(reader, start=2):
                try:
                    raw_active = (row.get("is_active") or "true").strip().lower()
                    if raw_active in {"true", "1", ""}:
                        is_active = True
                    elif raw_active in {"false", "0"}:
                        is_active = False
                    else:
                        raise ValueError(f"некорректный is_active={raw_active}")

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
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(f"Не удалось прочитать {path}: {exc}") from exc


def import_submissions_csv(
    path: Path, record_submission_fn: Callable[..., Submission]
) -> tuple[int, list[str]]:
    if not path.exists():
        raise StorageError(f"Файл не найден: {path}")

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {"student_id", "laboratory_id", "score"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise StorageError("В CSV попыток нужны колонки: student_id, laboratory_id, score")

            accepted = 0
            errors: list[str] = []
            for row_num, row in enumerate(reader, start=2):
                try:
                    score_raw = (row.get("score") or "").strip()
                    if not score_raw:
                        raise ValueError("пустое значение score")
                    record_submission_fn(
                        student_id=(row.get("student_id") or "").strip(),
                        laboratory_id=(row.get("laboratory_id") or "").strip(),
                        score=float(score_raw),
                        comment=(row.get("comment") or "").strip(),
                        status=(row.get("status") or "").strip().lower() or "submitted",
                    )
                    accepted += 1
                except (CourseTrackerError, ValueError) as exc:
                    errors.append(f"Строка {row_num}: {exc}")
            return accepted, errors
    except (OSError, UnicodeDecodeError) as exc:
        raise StorageError(f"Не удалось прочитать {path}: {exc}") from exc
