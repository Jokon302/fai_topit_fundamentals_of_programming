"""Пользовательские итераторы и ленивые генераторы для CourseTracker."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import TypeVar

from course_tracker.models import Course, LaboratoryWork, Student, Submission

T = TypeVar("T")


class SubmissionHistoryIterator:
    """Независимый итератор по отфильтрованной последовательности попыток."""

    def __init__(self, submissions: tuple[Submission, ...], student_id: str | None = None) -> None:
        self._submissions = submissions
        self._student_id = student_id
        self._index = 0

    def __iter__(self) -> SubmissionHistoryIterator:
        return self

    def __next__(self) -> Submission:
        while self._index < len(self._submissions):
            item = self._submissions[self._index]
            self._index += 1
            if self._student_id is None or item.student_id == self._student_id:
                return item
        raise StopIteration


class SubmissionHistoryView:
    """Переиспользуемое ленивое представление истории попыток сдачи."""

    def __init__(self, course: Course, student_id: str | None = None) -> None:
        if student_id is not None:
            course.get_student(student_id)
        self._course = course
        self._student_id = student_id

    def __iter__(self) -> SubmissionHistoryIterator:
        return SubmissionHistoryIterator(self._course.submissions, self._student_id)

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __repr__(self) -> str:
        return f"SubmissionHistoryView(student_id={self._student_id!r})"


def iter_matching_students(
    students: Iterable[Student], query: str
) -> Iterator[Student]:
    """Лениво находит студентов без учета регистра по id, имени или группе."""
    needle = query.strip().lower()
    for student in students:
        if (
            needle in student.student_id.lower()
            or needle in student.full_name.lower()
            or needle in student.group.lower()
        ):
            yield student


def iter_matching_labs(
    labs: Iterable[LaboratoryWork], query: str
) -> Iterator[LaboratoryWork]:
    """Лениво находит лабораторные работы по названию, описанию и тегам."""
    needle = query.strip().lower()
    for lab in labs:
        in_tags = any(needle in tag for tag in lab.tags)
        if (
            needle in lab.laboratory_id.lower()
            or needle in lab.title.lower()
            or needle in lab.description.lower()
            or in_tags
        ):
            yield lab


def iter_filtered(items: Iterable[T], predicate: Callable[[T], bool]) -> Iterator[T]:
    """Универсальный ленивый фильтр последовательности по предикату."""
    for item in items:
        if predicate(item):
            yield item


def iter_student_report_rows(course: Course) -> Iterator[dict[str, object]]:
    """Лениво формирует строки сводного отчета по студентам."""
    labs = list(course.labs.values())
    total_labs = len(labs)
    for student in course:
        subs = course.student_submissions(student.student_id)
        completed = len({s.laboratory_id for s in subs})
        mean_score = course.student_average_score(student.student_id)
        best_scores = [
            score
            for lab in labs
            if (score := course.best_score(student.student_id, lab.laboratory_id)) is not None
        ]
        avg_best = sum(best_scores) / len(best_scores) if best_scores else 0.0
        yield {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "group": student.group,
            "active": student.is_active,
            "attempts": len(subs),
            "completed": completed,
            "total_labs": total_labs,
            "best_average": round(avg_best, 2),
            "mean_score": round(mean_score, 2),
        }
