"""Сервисный слой CourseTracker: операции курса, снимки, отчеты и память."""

import copy
import sys
import tracemalloc
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import date, datetime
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


def classify_percent(percent: float) -> str:
    """Определяет диапазон оценки по процентам."""
    if percent >= 90:
        return "90-100"
    if percent >= 75:
        return "75-89"
    if percent >= 60:
        return "60-74"
    return "0-59"


class CourseService:
    """Основной сервис для работы с курсом, историей изменений и отчетами."""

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

    @property
    def undo_depth(self) -> int:
        return len(self._undo_stack)

    @property
    def has_snapshot(self) -> bool:
        return self._manual_snapshot is not None

    @contextmanager
    def transaction(self) -> Iterator[Course]:
        """При ошибке внутри блока with откатывает курс к копии."""
        backup = copy.deepcopy(self._course)
        try:
            yield self._course
        except Exception:
            self._course = backup
            raise

    def _run_mutation(self, action: Callable):
        snapshot = copy.deepcopy(self._course)
        with self.transaction():
            result = action()
        self._undo_stack.append(snapshot)
        return result

    @log_operation("load_state")
    def load(self, path: Path | None = None) -> None:
        """Загружает состояние курса из файла."""
        target = path or self._state_path
        if target is None:
            raise StorageError("Путь к файлу состояния не задан")
        self._course = load_state(target)
        self._undo_stack.clear()

    @log_operation("save_state")
    def save(self, path: Path | None = None) -> Path:
        """Сохраняет состояние курса в файл."""
        target = path or self._state_path
        if target is None:
            raise StorageError("Путь к файлу состояния не задан")
        save_state(self._course, target)
        return target

    @log_operation("snapshot_create")
    def create_snapshot(self) -> None:
        """Создает независимый снимок текущего состояния."""
        self._manual_snapshot = copy.deepcopy(self._course)

    @log_operation("snapshot_restore")
    def restore_snapshot(self) -> None:
        """Восстанавливает состояние из снимка, не ломая сам снимок."""
        if self._manual_snapshot is None:
            raise NotFoundError("Снимок еще не создан")
        self._undo_stack.append(copy.deepcopy(self._course))
        self._course = copy.deepcopy(self._manual_snapshot)

    @log_operation("undo")
    def undo(self) -> None:
        """Отменяет последнее успешное изменение."""
        if not self._undo_stack:
            raise NotFoundError("Нет изменений для отмены")
        self._course = self._undo_stack.pop()

    @log_operation("add_student")
    def add_student(self, student_id: str, full_name: str, group: str) -> Student:
        """Регистрирует нового студента."""
        return self._run_mutation(
            lambda: self._course.add_student(
                Student(student_id=student_id, full_name=full_name, group=group)
            )
        )

    def get_student(self, student_id: str) -> Student:
        """Возвращает студента по id."""
        return self._course.get_student(student_id)

    def list_students(self, sort_by: str = "id") -> list[Student]:
        """Возвращает список студентов с сортировкой по id, name или group."""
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
        """Деактивирует студента без удаления его сдач."""

        def _op():
            student = self._course.get_student(student_id)
            student.deactivate()
            return student

        return self._run_mutation(_op)

    @log_operation("activate_student")
    def activate_student(self, student_id: str) -> Student:
        """Активирует студента обратно."""

        def _op():
            student = self._course.get_student(student_id)
            student.activate()
            return student

        return self._run_mutation(_op)

    def search_students(self, query: str) -> list[Student]:
        """Ищет студентов без учета регистра."""
        if not query or not query.strip():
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
        """Добавляет лабораторную работу."""
        lab = LaboratoryWork(
            laboratory_id=laboratory_id,
            title=title,
            description=description,
            max_score=max_score,
            deadline=deadline,
            tags=normalize_tags(tags),
        )
        return self._run_mutation(lambda: self._course.add_lab(lab))

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        """Возвращает лабораторную работу по id."""
        return self._course.get_lab(laboratory_id)

    def list_labs(self) -> list[LaboratoryWork]:
        """Возвращает список работ, отсортированный по id."""
        return sorted(self._course.labs.values(), key=lambda lab: lab.laboratory_id.lower())

    def search_labs(self, query: str) -> list[LaboratoryWork]:
        """Ищет работы по названию, описанию и тегам."""
        if not query or not query.strip():
            raise ValidationError("Поисковый запрос не может быть пустым")
        return list(iter_matching_labs(self._course.labs.values(), query))

    @log_operation("submit")
    def submit(
        self,
        student_id: str,
        laboratory_id: str,
        score: float,
        comment: str = "",
        submitted_at: datetime | None = None,
    ) -> Submission:
        """Регистрирует новую попытку сдачи."""
        return self._run_mutation(
            lambda: self._course.record_submission(
                student_id=student_id,
                laboratory_id=laboratory_id,
                score=score,
                comment=comment,
                submitted_at=submitted_at,
            )
        )

    @log_operation("accept_submission")
    def accept_submission(self, student_id: str, laboratory_id: str, attempt: int) -> Submission:
        """Помечает попытку как принятую."""

        def _op():
            sub = self._course.find_submission(student_id, laboratory_id, attempt)
            sub.accept()
            return sub

        return self._run_mutation(_op)

    @log_operation("reject_submission")
    def reject_submission(
        self, student_id: str, laboratory_id: str, attempt: int, reason: str = ""
    ) -> Submission:
        """Отклоняет попытку с указанием причины."""

        def _op():
            sub = self._course.find_submission(student_id, laboratory_id, attempt)
            sub.reject(reason)
            return sub

        return self._run_mutation(_op)

    def history(self, student_id: str) -> SubmissionHistoryView:
        """Возвращает ленивое представление истории попыток студента."""
        return SubmissionHistoryView(self._course, student_id=student_id)

    def student_report(self, student_id: str) -> dict:
        """Собирает статистику по одному студенту."""
        student = self._course.get_student(student_id)
        labs = self.list_labs()
        subs = self._course.student_submissions(student_id)

        per_lab = []
        best_scores = []
        for lab in labs:
            lab_subs = [s for s in subs if s.laboratory_id == lab.laboratory_id]
            best = max((s.score for s in lab_subs), default=None)
            if best is not None:
                best_scores.append(best)
            per_lab.append(
                {
                    "laboratory_id": lab.laboratory_id,
                    "title": lab.title,
                    "max_score": lab.max_score,
                    "attempts": len(lab_subs),
                    "best_score": best,
                    "accepted": any(s.status == "accepted" for s in lab_subs),
                }
            )

        best_overall = 0.0
        best_overall_max = 100.0
        submitted_items = [item for item in per_lab if item["best_score"] is not None]
        if submitted_items:
            best_item = max(submitted_items, key=lambda item: item["best_score"])
            best_overall = best_item["best_score"]
            best_overall_max = best_item["max_score"]

        best_average = sum(best_scores) / len(best_scores) if best_scores else 0.0
        mean_score = self._course.student_average_score(student_id)
        missing = self._course.missing_labs(student_id)

        return {
            "student": student,
            "total_labs": len(labs),
            "completed_labs": len(best_scores),
            "attempts_count": len(subs),
            "best_overall": round(best_overall, 2),
            "best_overall_max": best_overall_max,
            "best_average": round(best_average, 2),
            "mean_score": round(mean_score, 2),
            "per_lab": per_lab,
            "missing_labs": missing,
        }

    def top_students(self, limit: int = 5) -> list[tuple[Student, float]]:
        """Возвращает рейтинг студентов по среднему из лучших баллов."""
        if limit <= 0:
            raise ValidationError("Количество позиций в рейтинге должно быть больше 0")

        scored = []
        labs = list(self._course.labs.values())
        for student in self._course:
            subs = self._course.student_submissions(student.student_id)
            if not subs:
                continue
            bests = []
            for lab in labs:
                score = self._course.best_score(student.student_id, lab.laboratory_id)
                if score is not None:
                    bests.append(score)
            best_avg = sum(bests) / len(bests) if bests else 0.0
            mean_all = self._course.student_average_score(student.student_id)
            scored.append((student, best_avg, mean_all))

        scored.sort(key=lambda item: (-item[1], -item[2], item[0].student_id.lower()))
        return [(st, round(avg, 2)) for st, avg, _ in scored[:limit]]

    def leaders(self) -> list[tuple[Student, float]]:
        """Возвращает всех лидеров при равенстве лучшего результата."""
        ranked = self.top_students(limit=max(1, len(self._course)))
        if not ranked:
            return []
        max_score = ranked[0][1]
        return [(st, score) for st, score in ranked if score == max_score]

    def group_report(self) -> dict:
        """Собирает сводный отчет по группе."""
        rows = list(iter_student_report_rows(self._course))
        distribution = {"90-100": 0, "75-89": 0, "60-74": 0, "0-59": 0}
        labs = self._course.labs

        for sub in self._course.submissions:
            max_score = labs[sub.laboratory_id].max_score
            percent = (sub.score / max_score) * 100.0
            distribution[classify_percent(percent)] += 1

        active_students = sum(1 for st in self._course if st.is_active)
        scored_means = [r["best_average"] for r in rows if r["attempts"] > 0]
        group_mean = round(sum(scored_means) / len(scored_means), 2) if scored_means else 0.0

        return {
            "course_title": self._course.title,
            "total_students": len(self._course),
            "active_students": active_students,
            "total_labs": len(labs),
            "total_attempts": len(self._course.submissions),
            "group_mean": group_mean,
            "distribution": distribution,
            "leaders": self.leaders(),
            "rows": rows,
        }

    def lab_report(self, laboratory_id: str) -> dict:
        """Собирает статистику по одной лабораторной работе."""
        lab = self._course.get_lab(laboratory_id)
        subs = [s for s in self._course.submissions if s.laboratory_id == laboratory_id]
        distribution = {"90-100": 0, "75-89": 0, "60-74": 0, "0-59": 0}
        scores = []
        accepted = 0
        rejected = 0
        submitted = 0
        unique_students = set()

        for sub in subs:
            unique_students.add(sub.student_id)
            scores.append(sub.score)
            distribution[classify_percent((sub.score / lab.max_score) * 100.0)] += 1
            if sub.status == "accepted":
                accepted += 1
            elif sub.status == "rejected":
                rejected += 1
            else:
                submitted += 1

        return {
            "lab": lab,
            "attempts_count": len(subs),
            "unique_students": len(unique_students),
            "accepted": accepted,
            "rejected": rejected,
            "submitted": submitted,
            "mean_score": round(sum(scores) / len(scores), 2) if scores else 0.0,
            "min_score": round(min(scores), 2) if scores else 0.0,
            "max_score": round(max(scores), 2) if scores else 0.0,
            "distribution": distribution,
        }

    def missing_report(self) -> list[tuple[Student, list[LaboratoryWork]]]:
        """Возвращает студентов, у которых есть несданные работы."""
        result = []
        for student in self.list_students("id"):
            missing = self._course.missing_labs(student.student_id)
            if missing:
                result.append((student, missing))
        return result

    @log_operation("import_students")
    def import_students(self, path: Path) -> tuple[int, list[str]]:
        """Импортирует студентов из CSV."""
        snapshot = copy.deepcopy(self._course)
        accepted, errors = import_students_csv(path, self._course.add_student)
        if accepted > 0:
            self._undo_stack.append(snapshot)
        return accepted, errors

    @log_operation("import_submissions")
    def import_submissions(self, path: Path) -> tuple[int, list[str]]:
        """Импортирует попытки сдачи из CSV."""
        snapshot = copy.deepcopy(self._course)
        accepted, errors = import_submissions_csv(path, self._course.record_submission)
        if accepted > 0:
            self._undo_stack.append(snapshot)
        return accepted, errors

    @log_operation("export_json")
    def export_json(self, path: Path) -> None:
        """Экспортирует сводку и состояние курса в JSON."""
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
            "raw_state": self._course.to_dict(),
        }
        export_report_json(payload, path)

    @log_operation("export_csv")
    def export_csv(self, path: Path) -> None:
        """Экспортирует таблицу отчета по студентам в CSV."""
        export_students_csv(iter_student_report_rows(self._course), path)

    def memory_summary(self) -> dict:
        """Возвращает число объектов, размеры коллекций и расход памяти."""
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

    def memory_profile(self, sample_size: int = 20_000) -> dict:
        """Сравнивает расход памяти при создании отчета списком и генератором."""
        if sample_size <= 0:
            raise ValidationError("Размер выборки должен быть больше 0")

        tracemalloc.start()
        rows_list = [
            f"s{i:05d} | Студент {i} | Попыток: {(i % 4) + 1} | Балл: {60 + (i % 41):.1f}"
            for i in range(sample_size)
        ]
        list_bytes = sys.getsizeof(rows_list)
        _ = sum(len(line) for line in rows_list)
        list_cur, list_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del rows_list

        tracemalloc.start()
        rows_gen = (
            f"s{i:05d} | Студент {i} | Попыток: {(i % 4) + 1} | Балл: {60 + (i % 41):.1f}"
            for i in range(sample_size)
        )
        gen_bytes = sys.getsizeof(rows_gen)
        _ = sum(len(line) for line in rows_gen)
        gen_cur, gen_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        return {
            "sample_size": sample_size,
            "list_container_bytes": list_bytes,
            "list_current_kb": list_cur / 1024,
            "list_peak_kb": list_peak / 1024,
            "gen_object_bytes": gen_bytes,
            "gen_current_kb": gen_cur / 1024,
            "gen_peak_kb": gen_peak / 1024,
        }
