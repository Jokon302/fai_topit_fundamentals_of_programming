"""Сервисный слой CourseTracker: операции, откат, отчеты и память."""

import copy
import sys
import tracemalloc
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from course_tracker.decorators import log_operation
from course_tracker.exceptions import NotFoundError, StorageError, ValidationError
from course_tracker.iterators import (
    SubmissionHistoryView,
    iter_matching_labs,
    iter_matching_students,
    iter_student_report_rows,
)
from course_tracker.models import Course, LaboratoryWork, Student, Submission, normalize_tags
from course_tracker.storage import (
    export_report_json,
    export_students_csv,
    import_students_csv,
    import_submissions_csv,
    load_state,
    save_state,
)

PROFILE_SAMPLE_SIZE = 20_000


def _score_distribution(submissions, labs: dict[str, LaboratoryWork]) -> dict[str, int]:
    distribution = {"90-100": 0, "75-89": 0, "60-74": 0, "0-59": 0}
    for sub in submissions:
        percent = (sub.score / labs[sub.laboratory_id].max_score) * 100.0
        if percent >= 90:
            distribution["90-100"] += 1
        elif percent >= 75:
            distribution["75-89"] += 1
        elif percent >= 60:
            distribution["60-74"] += 1
        else:
            distribution["0-59"] += 1
    return distribution


class CourseService:
    """Управление курсом, историей изменений, отчетами и профилированием."""

    def __init__(self, course: Course | None = None, state_path: Path | None = None) -> None:
        self._course = course if course is not None else Course()
        self._state_path = state_path
        self._undo_stack: list[Course] = []
        self._manual_snapshot: Course | None = None

    @property
    def course(self) -> Course:
        return self._course

    @property
    def state_path(self) -> Path | None:
        return self._state_path

    @contextmanager
    def transaction(self) -> Iterator[Course]:
        """Откатывает курс и стек undo при ошибке внутри блока with."""
        backup = copy.deepcopy(self._course)
        undo_len = len(self._undo_stack)
        try:
            yield self._course
        except Exception:
            self._course = backup
            del self._undo_stack[undo_len:]
            raise

    @contextmanager
    def _undo_step(self) -> Iterator[None]:
        snapshot = copy.deepcopy(self._course)
        try:
            yield
        except Exception:
            self._course = snapshot
            raise
        self._undo_stack.append(snapshot)

    @log_operation("load_state")
    def load(self) -> None:
        if self._state_path is None:
            raise StorageError("Путь к файлу состояния не задан")
        self._course = load_state(self._state_path)
        self._undo_stack.clear()

    @log_operation("save_state")
    def save(self) -> Path:
        if self._state_path is None:
            raise StorageError("Путь к файлу состояния не задан")
        save_state(self._course, self._state_path)
        return self._state_path

    @log_operation("snapshot_create")
    def create_snapshot(self) -> None:
        self._manual_snapshot = copy.deepcopy(self._course)

    @log_operation("snapshot_restore")
    def restore_snapshot(self) -> None:
        if self._manual_snapshot is None:
            raise NotFoundError("Снимок еще не создан")
        self._undo_stack.append(copy.deepcopy(self._course))
        self._course = copy.deepcopy(self._manual_snapshot)

    @log_operation("undo")
    def undo(self) -> None:
        if not self._undo_stack:
            raise NotFoundError("Нет изменений для отмены")
        self._course = self._undo_stack.pop()

    @log_operation("add_student")
    def add_student(self, student_id: str, full_name: str, group: str) -> Student:
        with self._undo_step():
            return self._course.add_student(Student(student_id, full_name, group))

    def get_student(self, student_id: str) -> Student:
        return self._course.get_student(student_id)

    def list_students(self, sort_by: str = "id") -> list[Student]:
        key_map = {
            "id": lambda s: (s.student_id.lower(),),
            "name": lambda s: (s.full_name.lower(), s.student_id.lower()),
            "group": lambda s: (s.group.lower(), s.full_name.lower(), s.student_id.lower()),
        }
        if sort_by not in key_map:
            raise ValidationError("Сортировка возможна только по: id, name, group")
        return sorted(self._course, key=key_map[sort_by])

    @log_operation("deactivate_student")
    def deactivate_student(self, student_id: str) -> Student:
        with self._undo_step():
            student = self._course.get_student(student_id)
            student.deactivate()
            return student

    @log_operation("activate_student")
    def activate_student(self, student_id: str) -> Student:
        with self._undo_step():
            student = self._course.get_student(student_id)
            student.activate()
            return student

    def search_students(self, query: str) -> list[Student]:
        if not query.strip():
            raise ValidationError("Поисковый запрос не может быть пустым")
        return list(iter_matching_students(self._course, query))

    @log_operation("add_lab")
    def add_lab(
        self,
        laboratory_id: str,
        title: str,
        max_score: float = 100.0,
        deadline: date | None = None,
        tags=(),
        description: str = "",
    ) -> LaboratoryWork:
        lab = LaboratoryWork(
            laboratory_id=laboratory_id,
            title=title,
            description=description,
            max_score=max_score,
            deadline=deadline,
            tags=normalize_tags(tags),
        )
        with self._undo_step():
            return self._course.add_lab(lab)

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        return self._course.get_lab(laboratory_id)

    def list_labs(self) -> list[LaboratoryWork]:
        return sorted(self._course.labs.values(), key=lambda lab: lab.laboratory_id.lower())

    def search_labs(self, query: str) -> list[LaboratoryWork]:
        if not query.strip():
            raise ValidationError("Поисковый запрос не может быть пустым")
        return list(iter_matching_labs(self._course.labs.values(), query))

    @log_operation("submit")
    def submit(self, student_id: str, laboratory_id: str, score: float, comment: str = "") -> Submission:
        with self._undo_step():
            return self._course.record_submission(student_id, laboratory_id, score, comment)

    @log_operation("accept_submission")
    def accept_submission(self, student_id: str, laboratory_id: str, attempt: int) -> Submission:
        with self._undo_step():
            sub = self._course.find_submission(student_id, laboratory_id, attempt)
            sub.accept()
            return sub

    @log_operation("reject_submission")
    def reject_submission(
        self, student_id: str, laboratory_id: str, attempt: int, reason: str = ""
    ) -> Submission:
        with self._undo_step():
            sub = self._course.find_submission(student_id, laboratory_id, attempt)
            sub.reject(reason)
            return sub

    def history(self, student_id: str) -> SubmissionHistoryView:
        return SubmissionHistoryView(self._course, student_id)

    def student_report(self, student_id: str) -> dict:
        student = self._course.get_student(student_id)
        labs = self.list_labs()
        subs = self._course.student_submissions(student_id)
        best_by_lab = self._course.best_scores_by_lab(student_id)

        attempts_by_lab: dict[str, int] = {}
        for sub in subs:
            attempts_by_lab[sub.laboratory_id] = attempts_by_lab.get(sub.laboratory_id, 0) + 1

        per_lab = [
            {
                "laboratory_id": lab.laboratory_id,
                "title": lab.title,
                "max_score": lab.max_score,
                "attempts": attempts_by_lab.get(lab.laboratory_id, 0),
                "best_score": best_by_lab.get(lab.laboratory_id),
            }
            for lab in labs
        ]

        submitted_items = [item for item in per_lab if item["best_score"] is not None]
        if submitted_items:
            best_item = max(
                submitted_items,
                key=lambda item: (item["best_score"] / item["max_score"], item["best_score"]),
            )
            best_overall = best_item["best_score"]
            best_overall_max = best_item["max_score"]
        else:
            best_overall = 0.0
            best_overall_max = 100.0

        mean_score = sum(s.score for s in subs) / len(subs) if subs else 0.0
        missing = [lab for lab in labs if lab.laboratory_id not in best_by_lab]
        return {
            "student": student,
            "total_labs": len(labs),
            "completed_labs": len(best_by_lab),
            "attempts_count": len(subs),
            "best_overall": round(best_overall, 2),
            "best_overall_max": best_overall_max,
            "mean_score": round(mean_score, 2),
            "per_lab": per_lab,
            "missing_labs": missing,
        }

    def top_students(self, limit: int = 5) -> list[tuple[Student, float]]:
        if limit <= 0:
            raise ValidationError("Количество позиций в рейтинге должно быть больше 0")

        scored = []
        for student in self._course:
            subs = self._course.student_submissions(student.student_id)
            if not subs:
                continue
            best_by_lab = self._course.best_scores_by_lab(student.student_id)
            best_avg = sum(best_by_lab.values()) / len(best_by_lab)
            mean_all = sum(s.score for s in subs) / len(subs)
            scored.append((student, best_avg, mean_all))

        scored.sort(key=lambda item: (-item[1], -item[2], item[0].student_id.lower()))
        return [(st, round(avg, 2)) for st, avg, _ in scored[:limit]]

    def leaders(self) -> list[tuple[Student, float]]:
        ranked = self.top_students(limit=max(1, len(self._course)))
        if not ranked:
            return []
        max_score = ranked[0][1]
        return [(st, score) for st, score in ranked if score == max_score]

    def group_report(self) -> dict:
        rows = list(iter_student_report_rows(self._course))
        labs = self._course.labs
        scored_rows = [r for r in rows if r["attempts"] > 0]
        group_mean = (
            round(sum(r["best_average"] for r in scored_rows) / len(scored_rows), 2)
            if scored_rows
            else 0.0
        )

        leaders_list: list[tuple[Student, float]] = []
        if scored_rows:
            scored_rows.sort(key=lambda r: (-r["best_average"], -r["mean_score"], r["student_id"].lower()))
            top_score = scored_rows[0]["best_average"]
            leaders_list = [
                (self._course.get_student(r["student_id"]), r["best_average"])
                for r in scored_rows
                if r["best_average"] == top_score
            ]

        return {
            "course_title": self._course.title,
            "total_students": len(self._course),
            "active_students": sum(1 for st in self._course if st.is_active),
            "total_labs": len(labs),
            "total_attempts": len(self._course.submissions),
            "group_mean": group_mean,
            "distribution": _score_distribution(self._course.submissions, labs),
            "leaders": leaders_list,
            "rows": rows,
        }

    def lab_report(self, laboratory_id: str) -> dict:
        lab = self._course.get_lab(laboratory_id)
        subs = [s for s in self._course.submissions if s.laboratory_id == laboratory_id]
        scores = [s.score for s in subs]
        return {
            "lab": lab,
            "attempts_count": len(subs),
            "unique_students": len({s.student_id for s in subs}),
            "accepted": sum(1 for s in subs if s.status == "accepted"),
            "rejected": sum(1 for s in subs if s.status == "rejected"),
            "submitted": sum(1 for s in subs if s.status == "submitted"),
            "mean_score": round(sum(scores) / len(scores), 2) if scores else 0.0,
            "min_score": round(min(scores), 2) if scores else 0.0,
            "max_score": round(max(scores), 2) if scores else 0.0,
            "distribution": _score_distribution(subs, self._course.labs),
        }

    def missing_report(self) -> list[tuple[Student, list[LaboratoryWork]]]:
        result = []
        for student in self.list_students("id"):
            missing = self._course.missing_labs(student.student_id)
            if missing:
                result.append((student, missing))
        return result

    @log_operation("import_students")
    def import_students(self, path: Path) -> tuple[int, list[str]]:
        snapshot = copy.deepcopy(self._course)
        accepted, errors = import_students_csv(path, self._course.add_student)
        if accepted > 0:
            self._undo_stack.append(snapshot)
        return accepted, errors

    @log_operation("import_submissions")
    def import_submissions(self, path: Path) -> tuple[int, list[str]]:
        snapshot = copy.deepcopy(self._course)
        accepted, errors = import_submissions_csv(path, self._course.record_submission)
        if accepted > 0:
            self._undo_stack.append(snapshot)
        return accepted, errors

    @log_operation("export_json")
    def export_json(self, path: Path) -> None:
        group_data = self.group_report()
        payload = {
            "course_title": self._course.title,
            "summary": {
                "total_students": group_data["total_students"],
                "active_students": group_data["active_students"],
                "total_labs": group_data["total_labs"],
                "total_attempts": group_data["total_attempts"],
                "group_mean": group_data["group_mean"],
                "distribution": group_data["distribution"],
                "leaders": [
                    {"student_id": st.student_id, "full_name": st.full_name, "score": sc}
                    for st, sc in group_data["leaders"]
                ],
            },
            "student_reports": group_data["rows"],
        }
        export_report_json(payload, path)

    @log_operation("export_csv")
    def export_csv(self, path: Path) -> None:
        export_students_csv(iter_student_report_rows(self._course), path)

    def memory_summary(self) -> dict:
        students_dict = self._course.students
        labs_dict = self._course.labs
        submissions_tuple = self._course.submissions

        tracemalloc.start()
        report_rows = list(iter_student_report_rows(self._course))
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del report_rows

        return {
            "students_count": len(students_dict),
            "labs_count": len(labs_dict),
            "submissions_count": len(submissions_tuple),
            "undo_snapshots": len(self._undo_stack),
            "students_dict_bytes": sys.getsizeof(students_dict),
            "labs_dict_bytes": sys.getsizeof(labs_dict),
            "submissions_tuple_bytes": sys.getsizeof(submissions_tuple),
            "current_kb": current_bytes / 1024,
            "peak_kb": peak_bytes / 1024,
        }

    def memory_profile(self) -> dict:
        tracemalloc.start()
        rows_list = [
            f"s{i:05d} | Студент {i} | Попыток: {(i % 4) + 1} | Балл: {60 + (i % 41):.1f}"
            for i in range(PROFILE_SAMPLE_SIZE)
        ]
        list_bytes = sys.getsizeof(rows_list)
        _ = sum(len(line) for line in rows_list)
        list_cur, list_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del rows_list

        tracemalloc.start()
        rows_gen = (
            f"s{i:05d} | Студент {i} | Попыток: {(i % 4) + 1} | Балл: {60 + (i % 41):.1f}"
            for i in range(PROFILE_SAMPLE_SIZE)
        )
        gen_bytes = sys.getsizeof(rows_gen)
        _ = sum(len(line) for line in rows_gen)
        gen_cur, gen_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        return {
            "sample_size": PROFILE_SAMPLE_SIZE,
            "list_container_bytes": list_bytes,
            "list_current_kb": list_cur / 1024,
            "list_peak_kb": list_peak / 1024,
            "gen_object_bytes": gen_bytes,
            "gen_current_kb": gen_cur / 1024,
            "gen_peak_kb": gen_peak / 1024,
        }
