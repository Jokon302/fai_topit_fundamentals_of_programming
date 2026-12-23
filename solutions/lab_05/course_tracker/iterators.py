"""Итераторы и генераторы для CourseTracker."""

from collections.abc import Iterable, Iterator

from course_tracker.models import Course, LaboratoryWork, Student, Submission


class SubmissionHistoryIterator:
    """Независимый итератор по истории попыток студента."""

    def __init__(self, submissions: tuple[Submission, ...], student_id: str) -> None:
        self._submissions = submissions
        self._student_id = student_id
        self._index = 0

    def __iter__(self) -> "SubmissionHistoryIterator":
        return self

    def __next__(self) -> Submission:
        while self._index < len(self._submissions):
            item = self._submissions[self._index]
            self._index += 1
            if item.student_id == self._student_id:
                return item
        raise StopIteration


class SubmissionHistoryView:
    """Представление истории попыток с поддержкой повторного обхода."""

    def __init__(self, course: Course, student_id: str) -> None:
        course.get_student(student_id)
        self._course = course
        self._student_id = student_id

    def __iter__(self) -> SubmissionHistoryIterator:
        return SubmissionHistoryIterator(self._course.submissions, self._student_id)


def iter_matching_students(students: Iterable[Student], query: str) -> Iterator[Student]:
    """Ищет студентов по id, имени или группе без учета регистра."""
    needle = query.strip().lower()
    for student in students:
        if (
            needle in student.student_id.lower()
            or needle in student.full_name.lower()
            or needle in student.group.lower()
        ):
            yield student


def iter_matching_labs(labs: Iterable[LaboratoryWork], query: str) -> Iterator[LaboratoryWork]:
    """Ищет лабораторные работы по id, названию, описанию и тегам."""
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


def iter_student_report_rows(course: Course) -> Iterator[dict]:
    """Лениво формирует строки сводного отчета по студентам."""
    total_labs = len(course.labs)
    for student in course:
        subs = course.student_submissions(student.student_id)
        best_by_lab = course.best_scores_by_lab(student.student_id)
        mean_score = sum(s.score for s in subs) / len(subs) if subs else 0.0
        avg_best = sum(best_by_lab.values()) / len(best_by_lab) if best_by_lab else 0.0
        yield {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "group": student.group,
            "active": student.is_active,
            "attempts": len(subs),
            "completed": len(best_by_lab),
            "total_labs": total_labs,
            "best_average": round(avg_best, 2),
            "mean_score": round(mean_score, 2),
        }
