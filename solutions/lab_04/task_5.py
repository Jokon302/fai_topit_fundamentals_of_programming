from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from typing import TypeVar, overload

try:
    from task_4 import Course, Student, Submission
except ImportError:
    from .task_4 import Course, Student, Submission

EventT = TypeVar("EventT", bound="CourseEvent")


class CourseEvent(ABC):
    """Абстрактное базовое событие учебного курса."""

    def __init__(self, created_at: datetime | None = None) -> None:
        self._created_at = created_at if created_at is not None else datetime.now()

    @property
    def created_at(self) -> datetime:
        """Время создания события."""
        return self._created_at

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Идентификатор студента, к которому относится событие."""

    @abstractmethod
    def describe(self) -> str:
        """Возвращает человекочитаемое описание события для временной шкалы."""

    def _format_time(self) -> str:
        return self._created_at.strftime("%Y-%m-%d %H:%M")


class SubmissionEvent(CourseEvent):
    """Событие сдачи лабораторной работы (использует Submission через композицию)."""

    def __init__(
        self, submission: Submission, created_at: datetime | None = None
    ) -> None:
        if not isinstance(submission, Submission):
            raise TypeError("Ожидается объект типа Submission")
        super().__init__(created_at)
        self._submission = submission

    @property
    def submission(self) -> Submission:
        """Данные попытки сдачи."""
        return self._submission

    @property
    def student_id(self) -> str:
        return self._submission.student_id

    def describe(self) -> str:
        sub = self._submission
        note = f" ({sub.comment})" if sub.comment else ""
        return (
            f"[{self._format_time()}] Сдача {sub.laboratory_id} | "
            f"{sub.student_id}: попытка {sub.attempt}, балл {sub.score:.1f}{note}"
        )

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
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}")
        if not isinstance(lesson_topic, str) or not lesson_topic.strip():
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
        """Тема занятия."""
        return self._lesson_topic

    @property
    def present(self) -> bool:
        """Признак присутствия студента."""
        return self._present

    def describe(self) -> str:
        status = "присутствовал" if self._present else "отсутствовал"
        return (
            f"[{self._format_time()}] Посещение ({status}) | "
            f"{self._student_id}: тема «{self._lesson_topic}»"
        )

    def __repr__(self) -> str:
        return (
            f"AttendanceEvent(student_id={self._student_id!r}, "
            f"lesson_topic={self._lesson_topic!r}, present={self._present!r})"
        )


class CommentEvent(CourseEvent):
    """Событие текстовой обратной связи преподавателя или ассистента."""

    def __init__(
        self,
        student_id: str,
        author: str,
        text: str,
        created_at: datetime | None = None,
    ) -> None:
        if not Student.is_valid_id(student_id):
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}")
        if not isinstance(author, str) or not author.strip():
            raise ValueError("Автор комментария не может быть пустым")
        if not isinstance(text, str) or not text.strip():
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
        """Автор комментария."""
        return self._author

    @property
    def text(self) -> str:
        """Текст обратной связи."""
        return self._text

    def describe(self) -> str:
        return (
            f"[{self._format_time()}] Комментарий от {self._author} | "
            f"{self._student_id}: {self._text}"
        )

    def __repr__(self) -> str:
        return (
            f"CommentEvent(student_id={self._student_id!r}, "
            f"author={self._author!r}, text={self._text!r})"
        )


class DeadlineEvent(CourseEvent):
    """Событие фиксации соблюдения дедлайна лабораторной работы."""

    def __init__(
        self,
        student_id: str,
        laboratory_id: str,
        on_time: bool = True,
        created_at: datetime | None = None,
    ) -> None:
        if not Student.is_valid_id(student_id):
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}")
        if not isinstance(laboratory_id, str) or not laboratory_id.strip():
            raise ValueError("Идентификатор работы не может быть пустым")
        super().__init__(created_at)
        self._student_id = student_id
        self._laboratory_id = laboratory_id.strip()
        self._on_time = bool(on_time)

    @property
    def student_id(self) -> str:
        return self._student_id

    @property
    def laboratory_id(self) -> str:
        """Идентификатор лабораторной работы."""
        return self._laboratory_id

    @property
    def on_time(self) -> bool:
        """Сдана ли работа в срок."""
        return self._on_time

    def describe(self) -> str:
        verdict = "в срок" if self._on_time else "с нарушением дедлайна"
        return (
            f"[{self._format_time()}] Дедлайн {self._laboratory_id} | "
            f"{self._student_id}: сдано {verdict}"
        )

    def __repr__(self) -> str:
        return (
            f"DeadlineEvent(student_id={self._student_id!r}, "
            f"laboratory_id={self._laboratory_id!r}, on_time={self._on_time!r})"
        )


class CourseJournal:
    """Журнал событий учебного курса с поддержкой индексации, срезов и ленивых выборок."""

    def __init__(self, course_title: str = "Основы программирования") -> None:
        if not isinstance(course_title, str) or not course_title.strip():
            raise ValueError("Название курса не может быть пустым")
        self._course_title = course_title.strip()
        self._events: list[CourseEvent] = []

    def add_event(self, event: CourseEvent) -> None:
        """Добавляет событие в журнал в хронологическом порядке записи."""
        if not isinstance(event, CourseEvent):
            raise TypeError("Ожидается объект-наследник CourseEvent")
        self._events.append(event)

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Лениво возвращает события указанного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type[EventT]) -> Iterator[EventT]:
        """Лениво возвращает события заданного типа."""
        if not isinstance(event_type, type) or not issubclass(event_type, CourseEvent):
            raise TypeError("event_type должен быть классом-наследником CourseEvent")
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict[str, object]:
        """Возвращает агрегированную статистику без раскрытия внутреннего списка событий."""
        by_type: dict[str, int] = {}
        scores: list[float] = []
        students: set[str] = set()

        for event in self._events:
            type_name = type(event).__name__
            by_type[type_name] = by_type.get(type_name, 0) + 1
            students.add(event.student_id)
            if isinstance(event, SubmissionEvent):
                scores.append(event.submission.score)

        avg_score = sum(scores) / len(scores) if scores else 0.0
        return {
            "course_title": self._course_title,
            "total_events": len(self._events),
            "unique_students": len(students),
            "by_type": by_type,
            "submission_count": len(scores),
            "average_submission_score": round(avg_score, 2),
        }

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        return iter(self._events)

    @overload
    def __getitem__(self, index: int) -> CourseEvent: ...

    @overload
    def __getitem__(self, index: slice) -> tuple[CourseEvent, ...]: ...

    def __getitem__(self, index: int | slice) -> CourseEvent | tuple[CourseEvent, ...]:
        if isinstance(index, slice):
            return tuple(self._events[index])
        return self._events[index]

    def __str__(self) -> str:
        return f"Журнал курса «{self._course_title}»: событий {len(self._events)}"

    def __repr__(self) -> str:
        return f"CourseJournal(course_title={self._course_title!r}, events={len(self._events)})"


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
    return "\n".join(event.describe() for event in events)


class ScoreView:
    """Переиспользуемый итерируемый объект для ленивого обхода баллов из событий сдачи."""

    def __init__(self, journal: CourseJournal) -> None:
        self._journal = journal

    def __iter__(self) -> Iterator[float]:
        for event in self._journal:
            if isinstance(event, SubmissionEvent):
                yield event.submission.score

    def __repr__(self) -> str:
        return f"ScoreView(journal={self._journal!r})"


class FilteredJournalView:
    """Переиспользуемое ленивое представление событий журнала по предикату."""

    def __init__(
        self,
        journal: CourseJournal,
        predicate: Callable[[CourseEvent], bool],
    ) -> None:
        if not callable(predicate):
            raise TypeError("Предикат должен быть вызываемым объектом")
        self._journal = journal
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        for event in self._journal:
            if self._predicate(event):
                yield event

    def __repr__(self) -> str:
        pred_name = getattr(self._predicate, "__name__", repr(self._predicate))
        return f"FilteredJournalView(journal={self._journal!r}, predicate={pred_name})"


def is_high_score_submission(event: CourseEvent) -> bool:
    """Именованный предикат: отбирает сдачи работ с баллом не ниже 90."""
    return isinstance(event, SubmissionEvent) and event.submission.score >= 90.0


if __name__ == "__main__":
    # Регистрация трех студентов в модели курса из задания 4
    course = Course("Основы программирования")
    for sid, full_name in [
        ("st_01", "анна смирнова"),
        ("st_02", "борис волков"),
        ("st_03", "дарья орлова"),
    ]:
        course.add_student(Student.from_full_name(sid, full_name))

    journal = CourseJournal(course.title)

    # Помощник регистрации сдачи сразу и в Course, и в CourseJournal
    def record_submission(sub: Submission, at: datetime) -> None:
        course.submit(sub)
        journal.add_event(SubmissionEvent(sub, created_at=at))

    # Набор из 10 событий разных типов, включая две попытки одной работы (lab_01 для st_01)
    journal.add_event(
        AttendanceEvent("st_01", "Итераторы и генераторы", True, datetime(2026, 12, 1, 10, 0))
    )
    journal.add_event(
        AttendanceEvent("st_02", "Итераторы и генераторы", True, datetime(2026, 12, 1, 10, 1))
    )
    journal.add_event(
        AttendanceEvent("st_03", "Итераторы и генераторы", False, datetime(2026, 12, 1, 10, 2))
    )

    record_submission(
        Submission("st_01", "lab_01", 1, 72.0, "нужно доработать протокол"),
        datetime(2026, 12, 2, 14, 15),
    )
    journal.add_event(
        CommentEvent("st_01", "Преподаватель", "Разделите StepRange и итератор", datetime(2026, 12, 2, 16, 0))
    )
    record_submission(
        Submission("st_02", "lab_01", 1, 84.0, "хорошо"),
        datetime(2026, 12, 3, 11, 20),
    )
    record_submission(
        Submission("st_01", "lab_01", 2, 93.0, "исправлено"),
        datetime(2026, 12, 4, 18, 40),
    )
    journal.add_event(
        CommentEvent("st_02", "Ассистент", "Проверьте граничный случай step < 0", datetime(2026, 12, 5, 12, 10))
    )
    record_submission(
        Submission("st_03", "lab_01", 1, 96.0, "отлично"),
        datetime(2026, 12, 6, 15, 5),
    )
    journal.add_event(
        CommentEvent("st_03", "Преподаватель", "Образцовое решение", datetime(2026, 12, 6, 17, 30))
    )

    assert len(journal) == 10
    print(str(journal))
    print("repr:", repr(journal))

    print("\n=== Временная шкала (render_timeline) ===")
    print(render_timeline(journal))

    print("\n=== Выборка событий студента st_01 ===")
    st1_events = list(journal.events_for_student("st_01"))
    print(render_timeline(st1_events))
    assert len(st1_events) == 4

    print("\n=== Выборка событий по типу AttendanceEvent ===")
    attendance_events = list(journal.events_by_type(AttendanceEvent))
    print(render_timeline(attendance_events))
    assert len(attendance_events) == 3

    print("\n=== Доступ по индексу и срезу ===")
    first_event = journal[0]
    slice_events = journal[2:5]
    print("journal[0]:", first_event.describe())
    print("journal[2:5]:")
    print(render_timeline(slice_events))
    assert isinstance(slice_events, tuple) and len(slice_events) == 3

    print("\n=== Статистика по ScoreView ===")
    score_view = ScoreView(journal)
    scores_pass_1 = list(score_view)
    scores_pass_2 = list(score_view)
    assert scores_pass_1 == scores_pass_2 == [72.0, 84.0, 93.0, 96.0]
    score_avg = sum(score_view) / len(scores_pass_1)
    print("Баллы (проход 1):", scores_pass_1)
    print("Баллы (проход 2):", scores_pass_2)
    print(f"Мин={min(score_view):.1f}, Макс={max(score_view):.1f}, Среднее={score_avg:.2f}")

    print("\n=== Расширение: DeadlineEvent без изменения render_timeline ===")
    journal.add_event(
        DeadlineEvent("st_01", "lab_01", on_time=True, created_at=datetime(2026, 12, 7, 9, 0))
    )
    journal.add_event(
        DeadlineEvent("st_02", "lab_02", on_time=False, created_at=datetime(2026, 12, 7, 9, 30))
    )
    assert len(journal) == 12
    print("Последние два события (срез journal[-2:]):")
    print(render_timeline(journal[-2:]))

    print("\n=== FilteredJournalView (именованная функция и lambda) ===")
    high_scores_view = FilteredJournalView(journal, is_high_score_submission)
    st2_view = FilteredJournalView(journal, lambda ev: ev.student_id == "st_02")

    print("Сдачи с баллом >= 90 (проход 1):")
    print(render_timeline(high_scores_view))
    assert list(high_scores_view) == list(high_scores_view)
    assert len(list(high_scores_view)) == 2

    print("\nСобытия студента st_02 (lambda, повторный обход):")
    first_st2 = [ev.describe() for ev in st2_view]
    second_st2 = [ev.describe() for ev in st2_view]
    assert first_st2 == second_st2
    assert len(first_st2) == 4
    print("\n".join(first_st2))

    print("\n=== Агрегированная сводка journal.summary() ===")
    summary_data = journal.summary()
    print(summary_data)
    assert summary_data["total_events"] == 12
    assert summary_data["unique_students"] == 3
    assert summary_data["submission_count"] == 4
    assert summary_data["average_submission_score"] == 86.25

    # Проверка, что изменение словаря summary не затрагивает журнал
    summary_data["total_events"] = 999
    assert len(journal) == 12

    print("\nПроверки task_5.py пройдены")
