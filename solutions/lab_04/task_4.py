from collections.abc import Iterator
from dataclasses import dataclass


@dataclass
class Submission:
    """Попытка сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        if not self.student_id.strip():
            raise ValueError("student_id не может быть пустым")
        if not self.laboratory_id.strip():
            raise ValueError("laboratory_id не может быть пустым")
        if self.attempt <= 0:
            raise ValueError("Номер попытки должен быть положительным")
        if not (0 <= self.score <= 100):
            raise ValueError("Балл должен быть в диапазоне от 0 до 100")
        self.score = float(self.score)

    def __lt__(self, other: "Submission") -> bool:
        if not isinstance(other, Submission):
            return NotImplemented
        return (self.attempt, self.score) < (other.attempt, other.score)


class Student:
    """Студент курса и список его сданных работ."""

    def __init__(self, student_id: str, name: str) -> None:
        if not self.is_valid_id(student_id):
            raise ValueError(f"Некорректный id студента: {student_id!r}")
        if not name.strip():
            raise ValueError("Имя студента не может быть пустым")
        self._student_id = student_id
        self._name = name.strip()
        self._submissions: list[Submission] = []

    @staticmethod
    def is_valid_id(student_id: str) -> bool:
        """Проверяет, что id состоит из букв, цифр, '_' или '-'."""
        if not isinstance(student_id, str) or not student_id:
            return False
        return all(ch.isalnum() or ch in "_-" for ch in student_id)

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> "Student":
        """Создает студента, очищая лишние пробелы и выравнивая регистр имени."""
        if not full_name.strip():
            raise ValueError("Полное имя не может быть пустым")
        normalized = " ".join(part.capitalize() for part in full_name.split())
        return cls(student_id=student_id, name=normalized)

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def submissions(self) -> tuple[Submission, ...]:
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        if not self._submissions:
            return 0.0
        return sum(s.score for s in self._submissions) / len(self._submissions)

    def add_submission(self, submission: Submission) -> None:
        """Добавляет попытку сдачи, проверяя владельца и дубликат попытки."""
        if submission.student_id != self._student_id:
            raise ValueError("student_id попытки не совпадает со студентом")
        for existing in self._submissions:
            if existing.laboratory_id == submission.laboratory_id and existing.attempt == submission.attempt:
                raise ValueError(f"Попытка {submission.attempt} по {submission.laboratory_id} уже есть")
        self._submissions.append(submission)

    def best_score(self, laboratory_id: str) -> float | None:
        """Возвращает максимальный балл по работе или None, если сдач не было."""
        scores = [s.score for s in self._submissions if s.laboratory_id == laboratory_id]
        return max(scores) if scores else None

    def sorted_submissions(self) -> tuple[Submission, ...]:
        """Возвращает отсортированный по попытке и баллу кортеж работ."""
        return tuple(sorted(self._submissions))

    def __len__(self) -> int:
        return len(self._submissions)

    def __iter__(self) -> Iterator[Submission]:
        return iter(self._submissions)

    def __str__(self) -> str:
        return f"{self._name} ({self._student_id}): работ={len(self)}, средний={self.average_score:.2f}"

    def __repr__(self) -> str:
        return f"Student(student_id={self._student_id!r}, name={self._name!r})"


class Course:
    """Учебный курс со списком студентов и приемом лабораторных работ."""

    def __init__(self, title: str = "Основы программирования") -> None:
        if not title.strip():
            raise ValueError("Название курса не может быть пустым")
        self._title = title.strip()
        self._students: dict[str, Student] = {}

    @property
    def title(self) -> str:
        return self._title

    def add_student(self, student: Student) -> None:
        """Добавляет студента на курс."""
        if student.student_id in self._students:
            raise ValueError(f"Студент {student.student_id} уже на курсе")
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        """Находит студента по id."""
        if student_id not in self._students:
            raise KeyError(f"Студент {student_id} не найден")
        return self._students[student_id]

    def submit(self, submission: Submission) -> None:
        """Регистрирует сдачу работы у нужного студента."""
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3) -> list[Student]:
        """Возвращает лучших студентов по среднему баллу."""
        if limit < 0:
            raise ValueError("limit не может быть отрицательным")
        with_works = [s for s in self._students.values() if len(s) > 0]
        ranked = sorted(with_works, key=lambda s: (-s.average_score, s.name))
        return ranked[:limit]

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._students

    def __len__(self) -> int:
        return len(self._students)

    def __iter__(self) -> Iterator[Student]:
        return iter(self._students.values())

    def __str__(self) -> str:
        return f"Курс '{self._title}' (студентов: {len(self)})"

    def __repr__(self) -> str:
        return f"Course(title={self._title!r})"


if __name__ == "__main__":
    print("Проверка id:", Student.is_valid_id("st_01"), Student.is_valid_id("st-02"), Student.is_valid_id("st 03"))

    anna = Student.from_full_name("st_01", "  анна   смирнова ")
    boris = Student("st_02", "Борис Волков")
    daria = Student.from_full_name("st_03", "дарья   орлова")
    ilya = Student("st_04", "Илья Соколов")

    for args in [("", "lab_01", 1, 80), ("st_01", "lab_01", 0, 80), ("st_01", "lab_01", 1, 105)]:
        try:
            Submission(*args)
        except ValueError as err:
            print("Отклонено:", args, "->", err)

    course = Course("Основы программирования")
    for st in (anna, boris, daria, ilya):
        course.add_student(st)

    # Специально добавляем вторую попытку раньше первой, чтобы проверить сортировку
    course.submit(Submission("st_01", "lab_01", 2, 92, "исправлено"))
    course.submit(Submission("st_01", "lab_01", 1, 74, "первая попытка"))
    course.submit(Submission("st_01", "lab_02", 1, 88, "хорошо"))
    course.submit(Submission("st_02", "lab_01", 1, 68))
    course.submit(Submission("st_02", "lab_02", 1, 75))
    course.submit(Submission("st_03", "lab_01", 1, 95, "отлично"))
    course.submit(Submission("st_03", "lab_02", 1, 97, "отлично"))

    print("\n" + str(course))
    print("len(course):", len(course))
    print("'st_01' in course:", "st_01" in course)
    print("'st_99' in course:", "st_99" in course)

    print("\nСтуденты на курсе:")
    for st in course:
        print(" ", st, "|", repr(st))

    print("\nТоп-3 студентов:")
    for i, st in enumerate(course.top_students(limit=3), 1):
        print(f"  {i}. {st.name} - {st.average_score:.2f}")

    print("\nРаботы Анны:")
    print("Всего попыток (len):", len(anna))
    print("Лучший балл по lab_01:", anna.best_score("lab_01"))
    print("Лучший балл по lab_99:", anna.best_score("lab_99"))
    print("Средний Ильи (без работ):", ilya.average_score)

    sub1 = Submission("st_01", "lab_01", 1, 74, "первая попытка")
    sub2 = Submission("st_01", "lab_01", 1, 74, "первая попытка")
    sub3 = Submission("st_01", "lab_01", 1, 74, "другой коммент")
    print("Сравнение ==:", sub1 == sub2, sub1 == sub3)

    print("Исходный порядок:", [(s.laboratory_id, s.attempt, s.score) for s in anna])
    print("Отсортированный:", [(s.laboratory_id, s.attempt, s.score) for s in anna.sorted_submissions()])
    print("После сортировки исходный остался прежним:", [(s.laboratory_id, s.attempt, s.score) for s in anna])
