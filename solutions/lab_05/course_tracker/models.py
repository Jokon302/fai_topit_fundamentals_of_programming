"""Модели предметной области CourseTracker и проверка их инвариантов."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from course_tracker.exceptions import DuplicateError, NotFoundError, ValidationError

VALID_SUBMISSION_STATUSES = frozenset({"submitted", "accepted", "rejected"})


def _validate_identifier(value: str, field_name: str) -> str:
    """Проверяет, что идентификатор является непустой строкой без пробелов."""
    if not isinstance(value, str) or not value:
        raise ValidationError(f"{field_name} не может быть пустым")
    if any(ch.isspace() for ch in value):
        raise ValidationError(f"{field_name} не должен содержать пробельные символы: {value!r}")
    return value


def _validate_non_empty_text(value: str, field_name: str) -> str:
    """Проверяет непустую строку и очищает крайние пробелы."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} не может быть пустым")
    return value.strip()


def normalize_tags(tags: set[str] | frozenset[str] | list[str] | tuple[str, ...]) -> frozenset[str]:
    """Приводит теги к множеству уникальных непустых строк в нижнем регистре."""
    cleaned: set[str] = set()
    for raw_tag in tags:
        if not isinstance(raw_tag, str):
            raise ValidationError("Тег должен быть строкой")
        tag = raw_tag.strip().lower()
        if tag:
            cleaned.add(tag)
    return frozenset(cleaned)


@dataclass
class Student:
    """Модель студента учебного курса."""

    student_id: str
    full_name: str
    group: str
    registered_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True

    def __post_init__(self) -> None:
        self.student_id = _validate_identifier(self.student_id, "Идентификатор студента")
        self.full_name = _validate_non_empty_text(self.full_name, "Полное имя студента")
        self.group = _validate_non_empty_text(self.group, "Учебная группа")
        if not isinstance(self.registered_at, datetime):
            raise ValidationError("Дата регистрации должна быть объектом datetime")
        self.is_active = bool(self.is_active)

    def activate(self) -> None:
        """Переводит студента в активное состояние."""
        self.is_active = True

    def deactivate(self) -> None:
        """Деактивирует студента без удаления его истории сдач."""
        self.is_active = False

    def to_dict(self) -> dict[str, Any]:
        """Сериализует студента в словарь для JSON-хранилища."""
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "group": self.group,
            "registered_at": self.registered_at.isoformat(),
            "is_active": self.is_active,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Student:
        """Восстанавливает студента из словаря."""
        return cls(
            student_id=str(data["student_id"]),
            full_name=str(data["full_name"]),
            group=str(data["group"]),
            registered_at=datetime.fromisoformat(str(data["registered_at"])),
            is_active=bool(data.get("is_active", True)),
        )


@dataclass
class LaboratoryWork:
    """Модель лабораторной работы учебного курса."""

    laboratory_id: str
    title: str
    description: str = ""
    max_score: float = 100.0
    deadline: date | None = None
    tags: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        self.laboratory_id = _validate_identifier(self.laboratory_id, "Идентификатор работы")
        self.title = _validate_non_empty_text(self.title, "Название лабораторной работы")
        if not isinstance(self.description, str):
            raise ValidationError("Описание работы должно быть строкой")
        self.description = self.description.strip()
        if (
            isinstance(self.max_score, bool)
            or not isinstance(self.max_score, (int, float))
            or self.max_score <= 0
        ):
            raise ValidationError("Максимальный балл должен быть положительным числом")
        self.max_score = float(self.max_score)
        if self.deadline is not None and not isinstance(self.deadline, date):
            raise ValidationError("Дедлайн должен быть объектом date или None")
        self.tags = normalize_tags(self.tags)

    def to_dict(self) -> dict[str, Any]:
        """Сериализует лабораторную работу в словарь."""
        return {
            "laboratory_id": self.laboratory_id,
            "title": self.title,
            "description": self.description,
            "max_score": self.max_score,
            "deadline": self.deadline.isoformat() if self.deadline is not None else None,
            "tags": sorted(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> LaboratoryWork:
        """Восстанавливает лабораторную работу из словаря."""
        raw_deadline = data.get("deadline")
        parsed_deadline = date.fromisoformat(str(raw_deadline)) if raw_deadline else None
        return cls(
            laboratory_id=str(data["laboratory_id"]),
            title=str(data["title"]),
            description=str(data.get("description", "")),
            max_score=float(data.get("max_score", 100.0)),
            deadline=parsed_deadline,
            tags=normalize_tags(data.get("tags", ())),
        )


@dataclass
class Submission:
    """Модель одной попытки сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=datetime.now)
    comment: str = ""
    status: str = "submitted"
    max_score: float = field(default=100.0, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.student_id = _validate_identifier(self.student_id, "Идентификатор студента")
        self.laboratory_id = _validate_identifier(self.laboratory_id, "Идентификатор работы")
        if isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть положительным целым числом")
        if (
            isinstance(self.max_score, bool)
            or not isinstance(self.max_score, (int, float))
            or self.max_score <= 0
        ):
            raise ValidationError("Верхняя граница результата должна быть положительной")
        self.max_score = float(self.max_score)
        if (
            isinstance(self.score, bool)
            or not isinstance(self.score, (int, float))
            or not (0 <= self.score <= self.max_score)
        ):
            raise ValidationError(
                f"Результат {self.score} вне допустимого диапазона [0, {self.max_score}]"
            )
        self.score = float(self.score)
        if not isinstance(self.submitted_at, datetime):
            raise ValidationError("Время сдачи должно быть объектом datetime")
        if not isinstance(self.comment, str):
            raise ValidationError("Комментарий должен быть строкой")
        self.comment = self.comment.strip()
        if self.status not in VALID_SUBMISSION_STATUSES:
            raise ValidationError(
                f"Недопустимый статус попытки: {self.status!r}"
            )

    def accept(self) -> None:
        """Помечает попытку как принятую."""
        self.status = "accepted"

    def reject(self, reason: str = "") -> None:
        """Отклоняет попытку и при необходимости обновляет комментарий."""
        self.status = "rejected"
        if reason.strip():
            self.comment = reason.strip()

    def to_dict(self) -> dict[str, Any]:
        """Сериализует попытку сдачи в словарь."""
        return {
            "student_id": self.student_id,
            "laboratory_id": self.laboratory_id,
            "attempt": self.attempt,
            "score": self.score,
            "submitted_at": self.submitted_at.isoformat(),
            "comment": self.comment,
            "status": self.status,
            "max_score": self.max_score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Submission:
        """Восстанавливает попытку сдачи из словаря."""
        return cls(
            student_id=str(data["student_id"]),
            laboratory_id=str(data["laboratory_id"]),
            attempt=int(data["attempt"]),
            score=float(data["score"]),
            submitted_at=datetime.fromisoformat(str(data["submitted_at"])),
            comment=str(data.get("comment", "")),
            status=str(data.get("status", "submitted")),
            max_score=float(data.get("max_score", 100.0)),
        )


class Course:
    """Учебный курс, объединяющий студентов, лабораторные работы и попытки сдачи."""

    def __init__(self, title: str = "Основы программирования") -> None:
        self._title = _validate_non_empty_text(title, "Название курса")
        self._students: dict[str, Student] = {}
        self._labs: dict[str, LaboratoryWork] = {}
        self._submissions: list[Submission] = []

    @property
    def title(self) -> str:
        """Название учебного курса."""
        return self._title

    @property
    def students(self) -> dict[str, Student]:
        """Копия словаря студентов, защищающая внутренний контейнер."""
        return dict(self._students)

    @property
    def labs(self) -> dict[str, LaboratoryWork]:
        """Копия словаря лабораторных работ."""
        return dict(self._labs)

    @property
    def submissions(self) -> tuple[Submission, ...]:
        """Неизменяемое представление всех попыток сдачи."""
        return tuple(self._submissions)

    def add_student(self, student: Student) -> Student:
        """Регистрирует нового студента в курсе."""
        if student.student_id in self._students:
            raise DuplicateError(
                f"Студент с идентификатором {student.student_id!r} уже зарегистрирован"
            )
        self._students[student.student_id] = student
        return student

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по идентификатору или возбуждает NotFoundError."""
        if student_id not in self._students:
            raise NotFoundError(f"Студент {student_id!r} не найден")
        return self._students[student_id]

    def add_lab(self, lab: LaboratoryWork) -> LaboratoryWork:
        """Добавляет новую лабораторную работу в курс."""
        if lab.laboratory_id in self._labs:
            raise DuplicateError(
                f"Лабораторная работа {lab.laboratory_id!r} уже существует"
            )
        self._labs[lab.laboratory_id] = lab
        return lab

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        """Возвращает лабораторную работу по идентификатору или возбуждает NotFoundError."""
        if laboratory_id not in self._labs:
            raise NotFoundError(f"Лабораторная работа {laboratory_id!r} не найдена")
        return self._labs[laboratory_id]

    def next_attempt_number(self, student_id: str, laboratory_id: str) -> int:
        """Вычисляет номер следующей попытки для пары (student_id, laboratory_id)."""
        existing = [
            sub.attempt
            for sub in self._submissions
            if sub.student_id == student_id and sub.laboratory_id == laboratory_id
        ]
        return max(existing, default=0) + 1

    def record_submission(
        self,
        student_id: str,
        laboratory_id: str,
        score: float,
        comment: str = "",
        status: str = "submitted",
        submitted_at: datetime | None = None,
    ) -> Submission:
        """Регистрирует новую попытку сдачи, проверяя существование студента и работы."""
        self.get_student(student_id)
        lab = self.get_lab(laboratory_id)
        attempt = self.next_attempt_number(student_id, laboratory_id)
        submission = Submission(
            student_id=student_id,
            laboratory_id=laboratory_id,
            attempt=attempt,
            score=score,
            submitted_at=submitted_at if submitted_at is not None else datetime.now(),
            comment=comment,
            status=status,
            max_score=lab.max_score,
        )
        self._submissions.append(submission)
        return submission

    def find_submission(
        self, student_id: str, laboratory_id: str, attempt: int
    ) -> Submission:
        """Находит конкретную попытку по студенту, работе и номеру попытки."""
        self.get_student(student_id)
        self.get_lab(laboratory_id)
        for sub in self._submissions:
            if (
                sub.student_id == student_id
                and sub.laboratory_id == laboratory_id
                and sub.attempt == attempt
            ):
                return sub
        raise NotFoundError(
            f"Попытка #{attempt} для студента {student_id!r} по работе {laboratory_id!r} не найдена"
        )

    def student_submissions(self, student_id: str) -> list[Submission]:
        """Возвращает список попыток указанного студента."""
        self.get_student(student_id)
        return [sub for sub in self._submissions if sub.student_id == student_id]

    def best_score(self, student_id: str, laboratory_id: str) -> float | None:
        """Возвращает лучший балл студента по указанной лабораторной работе."""
        self.get_student(student_id)
        self.get_lab(laboratory_id)
        return max(
            (
                sub.score
                for sub in self._submissions
                if sub.student_id == student_id and sub.laboratory_id == laboratory_id
            ),
            default=None,
        )

    def student_average_score(self, student_id: str) -> float:
        """Возвращает средний балл студента по всем его попыткам (0.0 при отсутствии сдач)."""
        subs = self.student_submissions(student_id)
        if not subs:
            return 0.0
        return sum(sub.score for sub in subs) / len(subs)

    def missing_labs(self, student_id: str) -> list[LaboratoryWork]:
        """Возвращает список лабораторных работ, по которым у студента еще нет ни одной попытки."""
        self.get_student(student_id)
        submitted_ids = {
            sub.laboratory_id for sub in self._submissions if sub.student_id == student_id
        }
        return [
            lab
            for lab_id, lab in self._labs.items()
            if lab_id not in submitted_ids
        ]

    def to_dict(self) -> dict[str, Any]:
        """Сериализует полное состояние курса в словарь."""
        return {
            "title": self._title,
            "students": [st.to_dict() for st in self._students.values()],
            "labs": [lab.to_dict() for lab in self._labs.values()],
            "submissions": [sub.to_dict() for sub in self._submissions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Course:
        """Восстанавливает курс из словаря с валидацией всех сущностей."""
        course = cls(title=str(data.get("title", "Основы программирования")))
        for st_data in data.get("students", []):
            course.add_student(Student.from_dict(st_data))
        for lab_data in data.get("labs", []):
            course.add_lab(LaboratoryWork.from_dict(lab_data))
        for sub_data in data.get("submissions", []):
            sub = Submission.from_dict(sub_data)
            course.get_student(sub.student_id)
            lab = course.get_lab(sub.laboratory_id)
            if sub.score > lab.max_score:
                raise ValidationError(
                    f"Результат {sub.score} превышает максимум {lab.max_score} для {lab.laboratory_id}"
                )
            course._submissions.append(sub)
        return course

    def __len__(self) -> int:
        return len(self._students)

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._students

    def __iter__(self) -> Iterator[Student]:
        return iter(self._students.values())

    def __str__(self) -> str:
        return (
            f"Курс «{self._title}» (студентов: {len(self._students)}, "
            f"работ: {len(self._labs)}, попыток: {len(self._submissions)})"
        )

    def __repr__(self) -> str:
        return (
            f"Course(title={self._title!r}, students={len(self._students)}, "
            f"labs={len(self._labs)}, submissions={len(self._submissions)})"
        )
