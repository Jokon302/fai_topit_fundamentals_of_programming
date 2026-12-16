from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass


@dataclass
class Submission:
    """Модель одной попытки сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.student_id, str) or not self.student_id.strip():
            raise ValueError("Идентификатор студента student_id не может быть пустым")
        if not isinstance(self.laboratory_id, str) or not self.laboratory_id.strip():
            raise ValueError("Идентификатор работы laboratory_id не может быть пустым")
        if isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt <= 0:
            raise ValueError("Номер попытки attempt должен быть положительным целым числом")
        if (
            isinstance(self.score, bool)
            or not isinstance(self.score, (int, float))
            or not (0 <= self.score <= 100)
        ):
            raise ValueError("Балл score должен находиться в диапазоне от 0 до 100")
        self.score = float(self.score)

    def __lt__(self, other: object) -> bool:
        """Сравнивает попытки для сортировки по (attempt, score)."""
        if not isinstance(other, Submission):
            return NotImplemented
        return (self.attempt, self.score) < (other.attempt, other.score)


class Student:
    """Модель студента и его сданных лабораторных работ."""

    def __init__(self, student_id: str, name: str) -> None:
        if not self.is_valid_id(student_id):
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Имя студента не может быть пустым")
        self._student_id = student_id
        self._name = name.strip()
        self._submissions: list[Submission] = []

    @staticmethod
    def is_valid_id(student_id: str) -> bool:
        """Проверяет корректность идентификатора (непустая строка из букв, цифр, '_' и '-')."""
        return (
            isinstance(student_id, str)
            and bool(student_id)
            and all(ch.isalnum() or ch in "_-" for ch in student_id)
        )

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> Student:
        """Создает объект Student из полного имени с нормализацией пробелов и регистра."""
        if not isinstance(full_name, str) or not full_name.strip():
            raise ValueError("Полное имя не может быть пустым")
        normalized = " ".join(part.capitalize() for part in full_name.split())
        return cls(student_id=student_id, name=normalized)

    @property
    def student_id(self) -> str:
        """Идентификатор студента."""
        return self._student_id

    @property
    def name(self) -> str:
        """Имя студента."""
        return self._name

    @property
    def submissions(self) -> tuple[Submission, ...]:
        """Неизменяемое представление списка сданных работ."""
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        """Средний балл по всем попыткам студента (0.0 при отсутствии работ)."""
        if not self._submissions:
            return 0.0
        return sum(sub.score for sub in self._submissions) / len(self._submissions)

    def add_submission(self, submission: Submission) -> None:
        """Добавляет попытку сдачи, проверяя принадлежность и уникальность попытки."""
        if not isinstance(submission, Submission):
            raise TypeError("Ожидается объект типа Submission")
        if submission.student_id != self._student_id:
            raise ValueError(
                f"Попытка принадлежит {submission.student_id!r}, а не {self._student_id!r}"
            )
        if any(
            existing.laboratory_id == submission.laboratory_id
            and existing.attempt == submission.attempt
            for existing in self._submissions
        ):
            raise ValueError(
                f"Попытка #{submission.attempt} по {submission.laboratory_id} уже зарегистрирована"
            )
        self._submissions.append(submission)

    def best_score(self, laboratory_id: str) -> float | None:
        """Возвращает лучший балл по указанной работе или None, если попыток не было."""
        return max(
            (sub.score for sub in self._submissions if sub.laboratory_id == laboratory_id),
            default=None,
        )

    def sorted_submissions(self) -> tuple[Submission, ...]:
        """Возвращает работы, отсортированные по номеру попытки и баллу, без изменения исходного списка."""
        return tuple(sorted(self._submissions, key=lambda sub: (sub.attempt, sub.score)))

    def __len__(self) -> int:
        return len(self._submissions)

    def __iter__(self) -> Iterator[Submission]:
        return iter(self._submissions)

    def __str__(self) -> str:
        return (
            f"{self._name} ({self._student_id}): "
            f"попыток {len(self)}, средний балл {self.average_score:.2f}"
        )

    def __repr__(self) -> str:
        return f"Student(student_id={self._student_id!r}, name={self._name!r})"


class Course:
    """Учебный курс, управляющий студентами и приемом лабораторных работ."""

    def __init__(self, title: str = "Основы программирования") -> None:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Название курса не может быть пустым")
        self._title = title.strip()
        self._students: dict[str, Student] = {}

    @property
    def title(self) -> str:
        """Название учебного курса."""
        return self._title

    def add_student(self, student: Student) -> None:
        """Регистрирует студента на курс."""
        if not isinstance(student, Student):
            raise TypeError("Ожидается объект типа Student")
        if student.student_id in self._students:
            raise ValueError(f"Студент {student.student_id!r} уже зарегистрирован на курсе")
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по идентификатору или возбуждает KeyError."""
        if student_id not in self._students:
            raise KeyError(f"Студент с id {student_id!r} не найден на курсе")
        return self._students[student_id]

    def submit(self, submission: Submission) -> None:
        """Принимает сдачу работы и сохраняет ее в карточку нужного студента."""
        if not isinstance(submission, Submission):
            raise TypeError("Ожидается объект типа Submission")
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3) -> list[Student]:
        """Возвращает до limit лучших студентов со сданными работами по среднему баллу."""
        if limit < 0:
            raise ValueError("Параметр limit не может быть отрицательным")
        active = [student for student in self._students.values() if len(student) > 0]
        ranked = sorted(active, key=lambda st: (-st.average_score, st.name))
        return ranked[:limit]

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._students

    def __len__(self) -> int:
        return len(self._students)

    def __iter__(self) -> Iterator[Student]:
        return iter(self._students.values())

    def __str__(self) -> str:
        return f"Курс «{self._title}» (студентов: {len(self)})"

    def __repr__(self) -> str:
        return f"Course(title={self._title!r})"


if __name__ == "__main__":
    print("=== Проверка статических методов и инвариантов ===")
    assert Student.is_valid_id("st_01") is True
    assert Student.is_valid_id("st-02") is True
    assert Student.is_valid_id("st 03") is False
    assert Student.is_valid_id("") is False

    anna = Student.from_full_name("st_01", "  анна   смирнова ")
    boris = Student("st_02", "Борис Волков")
    daria = Student.from_full_name("st_03", "дарья   орлова")
    ilya = Student("st_04", "Илья Соколов")

    assert anna.name == "Анна Смирнова"

    # Проверка отклонения некорректных инвариантов Submission
    invalid_cases = [
        ("", "lab_01", 1, 80),
        ("st_01", "  ", 1, 80),
        ("st_01", "lab_01", 0, 80),
        ("st_01", "lab_01", 1, 105),
        ("st_01", "lab_01", 1, -5),
    ]
    for args in invalid_cases:
        try:
            Submission(*args)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Ожидалась ошибка инварианта для {args}")

    course = Course("Основы программирования")
    for st in (anna, boris, daria, ilya):
        course.add_student(st)

    # Специально добавляем попытки вразброс, чтобы проверить сортировку без мутации
    submissions_data = [
        Submission("st_01", "lab_01", 2, 92, "исправлены замечания"),
        Submission("st_01", "lab_01", 1, 74, "первая попытка"),
        Submission("st_01", "lab_02", 1, 88, "хорошо"),
        Submission("st_02", "lab_01", 1, 68),
        Submission("st_02", "lab_02", 1, 75),
        Submission("st_03", "lab_01", 1, 95, "отлично"),
        Submission("st_03", "lab_02", 1, 97, "отлично"),
    ]
    for sub in submissions_data:
        course.submit(sub)

    print(course)
    print("Количество студентов (len):", len(course))
    print("'st_01' in course:", "st_01" in course)
    print("'st_99' in course:", "st_99" in course)

    assert len(course) == 4
    assert "st_01" in course
    assert "st_99" not in course

    print("\nСтуденты курса (iter):")
    for student in course:
        print(" ", str(student), "| repr:", repr(student))

    print("\nЛучшие студенты (top_students(limit=3)):")
    top = course.top_students(limit=3)
    for pos, student in enumerate(top, 1):
        print(f"  {pos}. {student.name} -> средний {student.average_score:.2f}")
    assert [s.student_id for s in top] == ["st_03", "st_01", "st_02"]

    # Проверка неизменяемости свойства submissions и работы len/iter/best_score
    assert isinstance(anna.submissions, tuple)
    assert len(anna) == 3
    assert anna.best_score("lab_01") == 92.0
    assert anna.best_score("lab_99") is None
    assert ilya.average_score == 0.0

    # Проверка сравнения по содержимому и сортировки без изменения исходного списка
    sub_copy = Submission("st_01", "lab_01", 1, 74, "первая попытка")
    sub_diff_comment = Submission("st_01", "lab_01", 1, 74, "другой комментарий")
    assert submissions_data[1] == sub_copy
    assert submissions_data[1] != sub_diff_comment

    original_order = [(s.laboratory_id, s.attempt, s.score) for s in anna]
    sorted_order = [(s.laboratory_id, s.attempt, s.score) for s in anna.sorted_submissions()]
    assert original_order == [("lab_01", 2, 92.0), ("lab_01", 1, 74.0), ("lab_02", 1, 88.0)]
    assert sorted_order == [("lab_01", 1, 74.0), ("lab_02", 1, 88.0), ("lab_01", 2, 92.0)]
    assert [(s.laboratory_id, s.attempt, s.score) for s in anna] == original_order
    assert list(sorted(anna)) == list(anna.sorted_submissions())

    print("\nИсходный порядок работ Анны:", original_order)
    print("Отсортированный по (attempt, score):", sorted_order)
    print("Проверки task_4.py пройдены")
