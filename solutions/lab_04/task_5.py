from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime

from task_4 import Course, Student, Submission


class CourseEvent(ABC):
    """Абстрактный базовый класс для событий учебного курса."""

    def __init__(self, created_at: datetime | None = None) -> None:
        self._created_at = created_at if created_at is not None else datetime.now()

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Идентификатор студента."""

    @abstractmethod
    def describe(self) -> str:
        """Возвращает текстовое описание события."""


class SubmissionEvent(CourseEvent):
    """Событие сдачи лабораторной работы."""

    def __init__(self, submission: Submission, created_at: datetime | None = None) -> None:
        super().__init__(created_at)
        self._submission = submission

    @property
    def submission(self) -> Submission:
        return self._submission

    @property
    def student_id(self) -> str:
        return self._submission.student_id

    def describe(self) -> str:
        s = self._submission
        time_str = self._created_at.strftime("%Y-%m-%d %H:%M")
        note = f" ({s.comment})" if s.comment else ""
        return f"[{time_str}] Сдача {s.laboratory_id} | {s.student_id}: попытка {s.attempt}, балл {s.score:.1f}{note}"

    def __repr__(self) -> str:
        return f"SubmissionEvent(submission={self._submission!r})"


class AttendanceEvent(CourseEvent):
    """Событие посещения занятия."""

    def __init__(
        self,
        student_id: str,
        lesson_topic: str,
        present: bool = True,
        created_at: datetime | None = None,
    ) -> None:
        if not Student.is_valid_id(student_id):
            raise ValueError(f"Некорректный id студента: {student_id!r}")
        if not lesson_topic.strip():
            raise ValueError("Тема занятия не может быть пустой")
        super().__init__(created_at)
        self._student_id = student_id
        self._lesson_topic = lesson_topic.strip()
        self._present = bool(present)

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def lesson_topic(self) -> str:
        return self._lesson_topic

    @property
    def present(self) -> bool:
        return self._present

    def describe(self) -> str:
        time_str = self._created_at.strftime("%Y-%m-%d %H:%M")
        status = "присутствовал" if self._present else "отсутствовал"
        return f"[{time_str}] Посещение ({status}) | {self._student_id}: тема '{self._lesson_topic}'"

    def __repr__(self) -> str:
        return (
            f"AttendanceEvent(student_id={self._student_id!r}, "
            f"lesson_topic={self._lesson_topic!r}, present={self._present!r})"
        )


class CommentEvent(CourseEvent):
    """Событие комментария преподавателя или ассистента."""

    def __init__(
        self,
        student_id: str,
        author: str,
        text: str,
        created_at: datetime | None = None,
    ) -> None:
        if not Student.is_valid_id(student_id):
            raise ValueError(f"Некорректный id студента: {student_id!r}")
        if not author.strip():
            raise ValueError("Автор не может быть пустым")
        if not text.strip():
            raise ValueError("Текст комментария не может быть пустым")
        super().__init__(created_at)
        self._student_id = student_id
        self._author = author.strip()
        self._text = text.strip()

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def author(self) -> str:
        return self._author

    @property
    def text(self) -> str:
        return self._text

    def describe(self) -> str:
        time_str = self._created_at.strftime("%Y-%m-%d %H:%M")
        return f"[{time_str}] Комментарий от {self._author} | {self._student_id}: {self._text}"

    def __repr__(self) -> str:
        return (
            f"CommentEvent(student_id={self._student_id!r}, "
            f"author={self._author!r}, text={self._text!r})"
        )


class DeadlineEvent(CourseEvent):
    """Событие проверки соблюдения дедлайна работы."""

    def __init__(
        self,
        student_id: str,
        laboratory_id: str,
        on_time: bool = True,
        created_at: datetime | None = None,
    ) -> None:
        if not Student.is_valid_id(student_id):
            raise ValueError(f"Некорректный id студента: {student_id!r}")
        if not laboratory_id.strip():
            raise ValueError("laboratory_id не может быть пустым")
        super().__init__(created_at)
        self._student_id = student_id
        self._laboratory_id = laboratory_id.strip()
        self._on_time = bool(on_time)

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def laboratory_id(self) -> str:
        return self._laboratory_id

    @property
    def on_time(self) -> bool:
        return self._on_time

    def describe(self) -> str:
        time_str = self._created_at.strftime("%Y-%m-%d %H:%M")
        verdict = "в срок" if self._on_time else "с опозданием"
        return f"[{time_str}] Дедлайн {self._laboratory_id} | {self._student_id}: сдано {verdict}"

    def __repr__(self) -> str:
        return (
            f"DeadlineEvent(student_id={self._student_id!r}, "
            f"laboratory_id={self._laboratory_id!r}, on_time={self._on_time!r})"
        )


class CourseJournal:
    """Журнал событий учебного курса."""

    def __init__(self, course_title: str = "Основы программирования") -> None:
        if not course_title.strip():
            raise ValueError("Название курса не может быть пустым")
        self._course_title = course_title.strip()
        self._events: list[CourseEvent] = []

    def add_event(self, event: CourseEvent) -> None:
        """Добавляет событие в конец журнала."""
        if not isinstance(event, CourseEvent):
            raise TypeError("Ожидается объект CourseEvent")
        self._events.append(event)

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Генератор событий конкретного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type) -> Iterator[CourseEvent]:
        """Генератор событий указанного класса."""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict:
        """Возвращает сводную статистику по журналу."""
        by_type: dict[str, int] = {}
        scores: list[float] = []
        students: set[str] = set()

        for event in self._events:
            name = type(event).__name__
            by_type[name] = by_type.get(name, 0) + 1
            students.add(event.student_id)
            if isinstance(event, SubmissionEvent):
                scores.append(event.submission.score)

        avg = sum(scores) / len(scores) if scores else 0.0
        return {
            "course_title": self._course_title,
            "total_events": len(self._events),
            "unique_students": len(students),
            "by_type": by_type,
            "submission_count": len(scores),
            "average_submission_score": round(avg, 2),
        }

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        return iter(self._events)

    def __getitem__(self, index: int | slice):
        if isinstance(index, slice):
            return tuple(self._events[index])
        return self._events[index]

    def __str__(self) -> str:
        return f"Журнал курса '{self._course_title}' (событий: {len(self._events)})"

    def __repr__(self) -> str:
        return f"CourseJournal(course_title={self._course_title!r}, events={len(self._events)})"


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
    return "\n".join(event.describe() for event in events)


class ScoreView:
    """Итерируемый объект для ленивого обхода баллов из событий сдачи."""

    def __init__(self, journal: CourseJournal) -> None:
        self._journal = journal

    def __iter__(self) -> Iterator[float]:
        for event in self._journal:
            if isinstance(event, SubmissionEvent):
                yield event.submission.score

    def __repr__(self) -> str:
        return f"ScoreView({self._journal!r})"


class FilteredJournalView:
    """Ленивая выборка событий журнала по условию (предикату)."""

    def __init__(self, journal: CourseJournal, predicate: Callable[[CourseEvent], bool]) -> None:
        self._journal = journal
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        for event in self._journal:
            if self._predicate(event):
                yield event

    def __repr__(self) -> str:
        return f"FilteredJournalView({self._journal!r})"


def is_high_score(event: CourseEvent) -> bool:
    """Проверяет, является ли событие сдачей с баллом от 90."""
    return isinstance(event, SubmissionEvent) and event.submission.score >= 90.0


if __name__ == "__main__":
    course = Course("Основы программирования")
    course.add_student(Student.from_full_name("st_01", "анна смирнова"))
    course.add_student(Student.from_full_name("st_02", "борис волков"))
    course.add_student(Student.from_full_name("st_03", "дарья орлова"))

    journal = CourseJournal(course.title)

    sub1 = Submission("st_01", "lab_01", 1, 72.0, "нужно доработать")
    sub2 = Submission("st_02", "lab_01", 1, 84.0, "хорошо")
    sub3 = Submission("st_01", "lab_01", 2, 93.0, "исправлено")
    sub4 = Submission("st_03", "lab_01", 1, 96.0, "отлично")

    for sub in (sub1, sub2, sub3, sub4):
        course.submit(sub)

    events = [
        AttendanceEvent("st_01", "Итераторы и генераторы", True, datetime(2026, 12, 1, 10, 0)),
        AttendanceEvent("st_02", "Итераторы и генераторы", True, datetime(2026, 12, 1, 10, 1)),
        AttendanceEvent("st_03", "Итераторы и генераторы", False, datetime(2026, 12, 1, 10, 2)),
        SubmissionEvent(sub1, datetime(2026, 12, 2, 14, 15)),
        CommentEvent("st_01", "Преподаватель", "Поправить логику отрицательного шага", datetime(2026, 12, 2, 16, 0)),
        SubmissionEvent(sub2, datetime(2026, 12, 3, 11, 20)),
        SubmissionEvent(sub3, datetime(2026, 12, 4, 18, 40)),
        CommentEvent("st_02", "Ассистент", "Проверить случай step < 0", datetime(2026, 12, 5, 12, 10)),
        SubmissionEvent(sub4, datetime(2026, 12, 6, 15, 5)),
        CommentEvent("st_03", "Преподаватель", "Замечаний нет", datetime(2026, 12, 6, 17, 30)),
    ]
    for ev in events:
        journal.add_event(ev)

    print(journal, "|", repr(journal))
    print("\nВременная шкала:")
    print(render_timeline(journal))

    print("\nСобытия студента st_01:")
    print(render_timeline(journal.events_for_student("st_01")))

    print("\nТолько посещения (AttendanceEvent):")
    print(render_timeline(journal.events_by_type(AttendanceEvent)))

    print("\nИндекс и срез:")
    print("journal[0]:", journal[0].describe())
    print("journal[2:5]:")
    print(render_timeline(journal[2:5]))

    print("\nСтатистика ScoreView:")
    scores = ScoreView(journal)
    first_pass = list(scores)
    second_pass = list(scores)
    print("Проход 1:", first_pass)
    print("Проход 2:", second_pass)
    print(f"Мин={min(scores):.1f}, Макс={max(scores):.1f}, Среднее={sum(scores) / len(first_pass):.2f}")

    print("\nДобавление DeadlineEvent (без правки render_timeline):")
    journal.add_event(DeadlineEvent("st_01", "lab_01", True, datetime(2026, 12, 7, 9, 0)))
    journal.add_event(DeadlineEvent("st_02", "lab_02", False, datetime(2026, 12, 7, 9, 30)))
    print(render_timeline(journal[-2:]))

    print("\nFilteredJournalView (именованная функция и lambda):")
    high_scores = FilteredJournalView(journal, is_high_score)
    print("Сдачи >= 90:")
    print(render_timeline(high_scores))

    st2_only = FilteredJournalView(journal, lambda e: e.student_id == "st_02")
    print("\nСобытия st_02 (проход 1):", len(list(st2_only)))
    print("События st_02 (проход 2):")
    print(render_timeline(st2_only))

    print("\nСводка summary():")
    info = journal.summary()
    print(info)
    info["total_events"] = 999
    print("После правки копии len(journal) =", len(journal))
