"""Модели предметной области CourseTracker и проверка инвариантов."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime

from course_tracker.exceptions import DuplicateError, NotFoundError, ValidationError

VALID_SUBMISSION_STATUSES = frozenset({"submitted", "accepted", "rejected"})


def _validate_identifier(value: str, field_name: str) -> str:
    if not value:
        raise ValidationError(f"{field_name} не может быть пустым")
    if any(ch.isspace() for ch in value):
        raise ValidationError(f"{field_name} не должен содержать пробелы: {value!r}")
    return value


def _validate_non_empty_text(value: str, field_name: str) -> str:
    if not value or not value.strip():
        raise ValidationError(f"{field_name} не может быть пустым")
    return value.strip()


def normalize_tags(tags) -> frozenset[str]:
    """Очищает теги, переводит в нижний регистр и убирает повторы."""
    cleaned = set()
    for raw_tag in tags:
        tag = str(raw_tag).strip().lower()
        if tag:
            cleaned.add(tag)
    return frozenset(cleaned)


@dataclass
class Student:
    """Студент учебного курса."""

    student_id: str
    full_name: str
    group: str
    registered_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True

    def __post_init__(self) -> None:
        self.student_id = _validate_identifier(self.student_id, "Идентификатор студента")
        self.full_name = _validate_non_empty_text(self.full_name, "Полное имя студента")
        self.group = _validate_non_empty_text(self.group, "Учебная группа")
        self.is_active = bool(self.is_active)

    def activate(self) -> None:
        self.is_active = True

    def deactivate(self) -> None:
        self.is_active = False

    def to_dict(self) -> dict:
        """Сериализует студента в словарь для JSON."""
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "group": self.group,
            "registered_at": self.registered_at.isoformat(),
            "is_active": self.is_active,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Student":
        """Создает студента из словаря."""
        return cls(
            student_id=data["student_id"],
            full_name=data["full_name"],
            group=data["group"],
            registered_at=datetime.fromisoformat(data["registered_at"]),
            is_active=bool(data.get("is_active", True)),
        )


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
        self.laboratory_id = _validate_identifier(self.laboratory_id, "Идентификатор работы")
        self.title = _validate_non_empty_text(self.title, "Название лабораторной работы")
        self.description = self.description.strip()
        if self.max_score <= 0:
            raise ValidationError("Максимальный балл должен быть больше 0")
        self.max_score = float(self.max_score)
        self.tags = normalize_tags(self.tags)

    def to_dict(self) -> dict:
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
    def from_dict(cls, data: dict) -> "LaboratoryWork":
        """Создает лабораторную работу из словаря."""
        raw_deadline = data.get("deadline")
        parsed_deadline = date.fromisoformat(raw_deadline) if raw_deadline else None
        return cls(
            laboratory_id=data["laboratory_id"],
            title=data["title"],
            description=data.get("description", ""),
            max_score=float(data.get("max_score", 100.0)),
            deadline=parsed_deadline,
            tags=normalize_tags(data.get("tags", ())),
        )


@dataclass
class Submission:
    """Одна попытка сдачи лабораторной работы."""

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
        if self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть положительным")
        if self.max_score <= 0:
            raise ValidationError("Максимальный балл должен быть больше 0")
        self.max_score = float(self.max_score)
        if not (0 <= self.score <= self.max_score):
            raise ValidationError(f"Результат {self.score} вне диапазона [0, {self.max_score}]")
        self.score = float(self.score)
        self.comment = self.comment.strip()
        if self.status not in VALID_SUBMISSION_STATUSES:
            raise ValidationError(f"Некорректный статус попытки: {self.status!r}")

    def accept(self) -> None:
        self.status = "accepted"

    def reject(self, reason: str = "") -> None:
        self.status = "rejected"
        if reason.strip():
            self.comment = reason.strip()

    def to_dict(self) -> dict:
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
    def from_dict(cls, data: dict) -> "Submission":
        """Создает попытку сдачи из словаря."""
        return cls(
            student_id=data["student_id"],
            laboratory_id=data["laboratory_id"],
            attempt=int(data["attempt"]),
            score=float(data["score"]),
            submitted_at=datetime.fromisoformat(data["submitted_at"]),
            comment=data.get("comment", ""),
            status=data.get("status", "submitted"),
            max_score=float(data.get("max_score", 100.0)),
        )


class Course:
    """Учебный курс: хранит студентов, работы и попытки сдачи."""

    def __init__(self, title: str = "Основы программирования") -> None:
        self._title = _validate_non_empty_text(title, "Название курса")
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
        """Регистрирует нового студента в курсе."""
        if student.student_id in self._students:
            raise DuplicateError(f"Студент {student.student_id!r} уже зарегистрирован")
        self._students[student.student_id] = student
        return student

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по id или выбрасывает NotFoundError."""
        if student_id not in self._students:
            raise NotFoundError(f"Студент {student_id!r} не найден")
        return self._students[student_id]

    def add_lab(self, lab: LaboratoryWork) -> LaboratoryWork:
        """Добавляет лабораторную работу в курс."""
        if lab.laboratory_id in self._labs:
            raise DuplicateError(f"Лабораторная работа {lab.laboratory_id!r} уже существует")
        self._labs[lab.laboratory_id] = lab
        return lab

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        """Возвращает лабораторную работу по id или выбрасывает NotFoundError."""
        if laboratory_id not in self._labs:
            raise NotFoundError(f"Лабораторная работа {laboratory_id!r} не найдена")
        return self._labs[laboratory_id]

    def next_attempt_number(self, student_id: str, laboratory_id: str) -> int:
        """Определяет номер следующей попытки для студента и работы."""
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
        """Сохраняет новую попытку сдачи, проверяя студента и работу."""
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

    def find_submission(self, student_id: str, laboratory_id: str, attempt: int) -> Submission:
        """Ищет попытку по студенту, работе и номеру попытки."""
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
            f"Попытка #{attempt} для {student_id!r} по работе {laboratory_id!r} не найдена"
        )

    def student_submissions(self, student_id: str) -> list[Submission]:
        """Возвращает список попыток выбранного студента."""
        self.get_student(student_id)
        return [sub for sub in self._submissions if sub.student_id == student_id]

    def best_score(self, student_id: str, laboratory_id: str) -> float | None:
        """Возвращает лучший балл студента по указанной работе."""
        self.get_student(student_id)
        self.get_lab(laboratory_id)
        scores = [
            sub.score
            for sub in self._submissions
            if sub.student_id == student_id and sub.laboratory_id == laboratory_id
        ]
        return max(scores) if scores else None

    def student_average_score(self, student_id: str) -> float:
        """Считает средний балл по всем попыткам студента."""
        subs = self.student_submissions(student_id)
        if not subs:
            return 0.0
        return sum(sub.score for sub in subs) / len(subs)

    def missing_labs(self, student_id: str) -> list[LaboratoryWork]:
        """Возвращает работы, по которым у студента еще нет сдач."""
        self.get_student(student_id)
        submitted_ids = {
            sub.laboratory_id for sub in self._submissions if sub.student_id == student_id
        }
        return [lab for lab_id, lab in self._labs.items() if lab_id not in submitted_ids]

    def to_dict(self) -> dict:
        """Сериализует весь курс в словарь."""
        return {
            "title": self._title,
            "students": [st.to_dict() for st in self._students.values()],
            "labs": [lab.to_dict() for lab in self._labs.values()],
            "submissions": [sub.to_dict() for sub in self._submissions],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Course":
        """Восстанавливает курс из словаря."""
        course = cls(title=data.get("title", "Основы программирования"))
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
                    f"Результат {sub.score} больше максимума {lab.max_score} для {lab.laboratory_id}"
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
            f"Курс '{self._title}' (студентов: {len(self._students)}, "
            f"работ: {len(self._labs)}, попыток: {len(self._submissions)})"
        )

    def __repr__(self) -> str:
        return (
            f"Course(title={self._title!r}, students={len(self._students)}, "
            f"labs={len(self._labs)}, submissions={len(self._submissions)})"
        )
