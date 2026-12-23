"""Модели предметной области CourseTracker и проверка инвариантов."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime

from course_tracker.exceptions import DuplicateError, NotFoundError, ValidationError

VALID_STATUSES = frozenset({"submitted", "accepted", "rejected"})


def _check_id(value: str, label: str) -> str:
    if not value or any(ch.isspace() for ch in value):
        raise ValidationError(f"{label} не может быть пустым или содержать пробелы")
    return value


def _check_text(value: str, label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(f"{label} не может быть пустым")
    return cleaned


def normalize_tags(tags) -> frozenset[str]:
    """Приводит теги к нижнему регистру и убирает пустые значения и повторы."""
    return frozenset(str(tag).strip().lower() for tag in tags if str(tag).strip())


@dataclass
class Student:
    """Студент учебного курса."""

    student_id: str
    full_name: str
    group: str
    registered_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True

    def __post_init__(self) -> None:
        self.student_id = _check_id(self.student_id, "Идентификатор студента")
        self.full_name = _check_text(self.full_name, "Полное имя студента")
        self.group = _check_text(self.group, "Учебная группа")
        self.is_active = bool(self.is_active)

    def activate(self) -> None:
        self.is_active = True

    def deactivate(self) -> None:
        self.is_active = False


@dataclass
class LaboratoryWork:
    """Лабораторная работа учебного курса."""

    laboratory_id: str
    title: str
    description: str = ""
    max_score: float = 100.0
    deadline: date | None = None
    tags: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        self.laboratory_id = _check_id(self.laboratory_id, "Идентификатор работы")
        self.title = _check_text(self.title, "Название лабораторной работы")
        self.description = self.description.strip()
        if self.max_score <= 0:
            raise ValidationError("Максимальный балл должен быть больше 0")
        self.max_score = float(self.max_score)
        self.tags = normalize_tags(self.tags)


@dataclass
class Submission:
    """Попытка сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=datetime.now)
    comment: str = ""
    status: str = "submitted"
    max_score: float = field(default=100.0, repr=False, compare=False)

    def __post_init__(self) -> None:
        self.student_id = _check_id(self.student_id, "Идентификатор студента")
        self.laboratory_id = _check_id(self.laboratory_id, "Идентификатор работы")
        if self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть положительным")
        if self.max_score <= 0:
            raise ValidationError("Максимальный балл должен быть больше 0")
        self.max_score = float(self.max_score)
        if not (0 <= self.score <= self.max_score):
            raise ValidationError(f"Результат {self.score} вне диапазона [0, {self.max_score}]")
        self.score = float(self.score)
        self.comment = self.comment.strip()
        if self.status not in VALID_STATUSES:
            raise ValidationError(f"Некорректный статус попытки: {self.status}")

    def accept(self) -> None:
        self.status = "accepted"

    def reject(self, reason: str = "") -> None:
        self.status = "rejected"
        if reason.strip():
            self.comment = reason.strip()


class Course:
    """Учебный курс: хранит студентов, работы и попытки сдачи."""

    def __init__(self, title: str = "Основы программирования") -> None:
        self._title = _check_text(title, "Название курса")
        self._students: dict[str, Student] = {}
        self._labs: dict[str, LaboratoryWork] = {}
        self._submissions: list[Submission] = []

    @property
    def title(self) -> str:
        return self._title

    @property
    def students(self) -> dict[str, Student]:
        return dict(self._students)

    @property
    def labs(self) -> dict[str, LaboratoryWork]:
        return dict(self._labs)

    @property
    def submissions(self) -> tuple[Submission, ...]:
        return tuple(self._submissions)

    def add_student(self, student: Student) -> Student:
        if student.student_id in self._students:
            raise DuplicateError(f"Студент {student.student_id} уже зарегистрирован")
        self._students[student.student_id] = student
        return student

    def get_student(self, student_id: str) -> Student:
        if student_id not in self._students:
            raise NotFoundError(f"Студент {student_id} не найден")
        return self._students[student_id]

    def add_lab(self, lab: LaboratoryWork) -> LaboratoryWork:
        if lab.laboratory_id in self._labs:
            raise DuplicateError(f"Лабораторная работа {lab.laboratory_id} уже существует")
        self._labs[lab.laboratory_id] = lab
        return lab

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        if laboratory_id not in self._labs:
            raise NotFoundError(f"Лабораторная работа {laboratory_id} не найдена")
        return self._labs[laboratory_id]

    def add_existing_submission(self, submission: Submission) -> None:
        """Добавляет готовую запись попытки (например, при загрузке из JSON)."""
        self.get_student(submission.student_id)
        lab = self.get_lab(submission.laboratory_id)
        if submission.score > lab.max_score:
            raise ValidationError(f"Результат {submission.score} больше максимума {lab.max_score}")
        self._submissions.append(submission)

    def record_submission(
        self,
        student_id: str,
        laboratory_id: str,
        score: float,
        comment: str = "",
        status: str = "submitted",
    ) -> Submission:
        """Регистрирует новую попытку и автоматически назначает её номер."""
        self.get_student(student_id)
        lab = self.get_lab(laboratory_id)
        attempt = (
            max(
                (
                    s.attempt
                    for s in self._submissions
                    if s.student_id == student_id and s.laboratory_id == laboratory_id
                ),
                default=0,
            )
            + 1
        )
        submission = Submission(
            student_id=student_id,
            laboratory_id=laboratory_id,
            attempt=attempt,
            score=score,
            comment=comment,
            status=status,
            max_score=lab.max_score,
        )
        self._submissions.append(submission)
        return submission

    def find_submission(self, student_id: str, laboratory_id: str, attempt: int) -> Submission:
        self.get_student(student_id)
        self.get_lab(laboratory_id)
        for sub in self._submissions:
            if (
                sub.student_id == student_id
                and sub.laboratory_id == laboratory_id
                and sub.attempt == attempt
            ):
                return sub
        raise NotFoundError(f"Попытка #{attempt} для {student_id} по {laboratory_id} не найдена")

    def student_submissions(self, student_id: str) -> list[Submission]:
        self.get_student(student_id)
        return [sub for sub in self._submissions if sub.student_id == student_id]

    def best_scores_by_lab(self, student_id: str) -> dict[str, float]:
        """Возвращает {laboratory_id: лучший балл} для студента."""
        self.get_student(student_id)
        best: dict[str, float] = {}
        for sub in self._submissions:
            if sub.student_id == student_id:
                if sub.laboratory_id not in best or sub.score > best[sub.laboratory_id]:
                    best[sub.laboratory_id] = sub.score
        return best

    def best_score(self, student_id: str, laboratory_id: str) -> float | None:
        self.get_student(student_id)
        self.get_lab(laboratory_id)
        scores = [
            sub.score
            for sub in self._submissions
            if sub.student_id == student_id and sub.laboratory_id == laboratory_id
        ]
        return max(scores) if scores else None

    def student_average_score(self, student_id: str) -> float:
        subs = self.student_submissions(student_id)
        return sum(sub.score for sub in subs) / len(subs) if subs else 0.0

    def missing_labs(self, student_id: str) -> list[LaboratoryWork]:
        self.get_student(student_id)
        submitted_ids = {
            sub.laboratory_id for sub in self._submissions if sub.student_id == student_id
        }
        return [lab for lab_id, lab in self._labs.items() if lab_id not in submitted_ids]

    def __len__(self) -> int:
        return len(self._students)

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._students

    def __iter__(self) -> Iterator[Student]:
        return iter(self._students.values())

    def __str__(self) -> str:
        return f"Курс '{self._title}' (студентов: {len(self._students)}, работ: {len(self._labs)})"

    def __repr__(self) -> str:
        return f"Course(title={self._title!r}, students={len(self._students)}, labs={len(self._labs)})"
