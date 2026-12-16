"""Интерактивный консольный интерфейс приложения CourseTracker."""

from __future__ import annotations

import shlex
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import TextIO

from course_tracker.decorators import configure_logging
from course_tracker.exceptions import CommandError, CourseTrackerError
from course_tracker.services import CourseService

DEFAULT_STATE_PATH = Path("data/state.json")
DEFAULT_LOG_PATH = Path("data/course_tracker.log")

HELP_TEXT = """Доступные команды CourseTracker:
  help                                         показать справку
  exit                                         сохранить состояние и выйти

  student add <id> "<фио>" <группа>            добавить студента
  student list [id|name|group]                 список студентов
  student show <id>                            карточка студента
  student deactivate <id>                      деактивировать студента
  student activate <id>                        активировать студента
  student search <запрос>                      поиск студентов без учета регистра

  lab add <id> "<назв>" <макс> <YYYY-MM-DD> <теги> ["<описание>"]
                                               добавить лабораторную работу
  lab list                                     список лабораторных работ
  lab show <id>                                подробности о работе
  lab search <запрос>                          поиск по названию, описанию и тегам

  submit <student_id> <lab_id> <балл> ["<комм>"]
                                               сохранить новую попытку сдачи
  submission accept <student_id> <lab_id> <попытка>
                                               принять попытку
  submission reject <student_id> <lab_id> <попытка> ["<причина>"]
                                               отклонить попытку
  history <student_id>                         история попыток студента

  report student <id>                          отчет по студенту
  report group                                 сводный отчет по группе
  report lab <id>                              отчет по лабораторной работе
  report missing                               несданные работы студентов
  top [N]                                      рейтинг лучших студентов (по умолч. 5)

  import students <путь.csv>                   импорт студентов из CSV
  import submissions <путь.csv>                импорт попыток из CSV
  export json <путь.json>                      экспорт отчета в JSON
  export csv <путь.csv>                        экспорт таблицы студентов в CSV
  save                                         сохранить состояние сейчас

  snapshot create                              создать снимок состояния
  snapshot restore                             восстановить последний снимок
  undo                                         отменить последнее изменение

  memory                                       сводка объектов и памяти
  memory profile                               сравнение памяти списка и генератора

Пример:
  student add s001 "Анна Смирнова" P3120
  lab add lab_01 "Базовые типы" 100 2026-10-15 python,types
  submit s001 lab_01 87.5 "Первая попытка"
"""


def split_command_line(line: str) -> list[str]:
    """Разбирает строку команды с поддержкой кавычек и путей с обратным слешем."""
    lexer = shlex.shlex(line, posix=False)
    lexer.whitespace_split = True
    lexer.commenters = ""
    tokens: list[str] = []
    for token in lexer:
        if len(token) >= 2 and token[0] == token[-1] and token[0] in ('"', "'"):
            token = token[1:-1]
        tokens.append(token)
    return tokens


def _parse_float(raw: str, label: str) -> float:
    try:
        return float(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалось число для параметра {label}, получено: {raw!r}") from exc


def _parse_int(raw: str, label: str) -> int:
    try:
        return int(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалось целое число для параметра {label}, получено: {raw!r}") from exc


def _parse_date(raw: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалась дата в формате YYYY-MM-DD, получено: {raw!r}") from exc


class CourseTrackerCLI:
    """Консольная оболочка REPL, делегирующая всю бизнес-логику CourseService."""

    def __init__(
        self,
        service: CourseService,
        input_stream: TextIO | None = None,
        output_stream: TextIO | None = None,
    ) -> None:
        self._service = service
        self._in = input_stream if input_stream is not None else sys.stdin
        self._out = output_stream if output_stream is not None else sys.stdout
        self._running = True

        self._handlers: dict[str, Callable[[list[str]], str]] = {
            "help": self._cmd_help,
            "exit": self._cmd_exit,
            "student": self._cmd_student,
            "lab": self._cmd_lab,
            "submit": self._cmd_submit,
            "submission": self._cmd_submission,
            "history": self._cmd_history,
            "report": self._cmd_report,
            "top": self._cmd_top,
            "import": self._cmd_import,
            "export": self._cmd_export,
            "save": self._cmd_save,
            "snapshot": self._cmd_snapshot,
            "undo": self._cmd_undo,
            "memory": self._cmd_memory,
        }

    def _println(self, text: str = "") -> None:
        print(text, file=self._out)

    def execute_line(self, line: str) -> str | None:
        """Разбирает и выполняет одну строку команды, возвращая текст ответа."""
        stripped = line.strip()
        if not stripped:
            return None

        try:
            parts = split_command_line(stripped)
        except ValueError as exc:
            raise CommandError(f"Ошибка разбора кавычек: {exc}") from exc

        cmd = parts[0].lower()
        handler = self._handlers.get(cmd)
        if handler is None:
            raise CommandError(
                f"Неизвестная команда: {parts[0]}. Введите help для списка команд."
            )
        return handler(parts[1:])

    def run(self) -> int:
        """Запускает интерактивный цикл ввода команд."""
        self._println("CourseTracker 1.0")
        self._println("Введите help для просмотра команд.\n")

        while self._running:
            self._out.write("course-tracker> ")
            self._out.flush()
            try:
                line = self._in.readline()
            except KeyboardInterrupt:
                self._println()
                self._cmd_exit([])
                break

            if line == "":
                self._cmd_exit([])
                break

            try:
                response = self.execute_line(line)
                if response:
                    self._println(response)
            except CourseTrackerError as exc:
                self._println(f"Ошибка: {exc}")

        return 0

    # --- Обработчики команд ---

    def _cmd_help(self, args: list[str]) -> str:
        if args:
            raise CommandError("Команда help не принимает аргументов")
        return HELP_TEXT.rstrip()

    def _cmd_exit(self, args: list[str]) -> str:
        if args:
            raise CommandError("Команда exit не принимает аргументов")
        if self._service.state_path is not None:
            self._service.save()
        self._running = False
        return "Работа завершена."

    def _cmd_student(self, args: list[str]) -> str:
        if not args:
            raise CommandError("Укажите подкоманду student: add, list, show, activate, deactivate, search")

        sub = args[0].lower()
        rest = args[1:]
        match sub:
            case "add" if len(rest) == 3:
                student = self._service.add_student(rest[0], rest[1], rest[2])
                return f"Студент {student.student_id} добавлен."
            case "list" if len(rest) in {0, 1}:
                sort_by = rest[0].lower() if rest else "id"
                students = self._service.list_students(sort_by)
                if not students:
                    return "Список студентов пуст."
                lines = []
                for st in students:
                    state = "активен" if st.is_active else "деактивирован"
                    lines.append(f"{st.student_id} | {st.full_name} | {st.group} | {state}")
                return "\n".join(lines)
            case "show" if len(rest) == 1:
                st = self._service.get_student(rest[0])
                state = "активен" if st.is_active else "деактивирован"
                return (
                    f"ID: {st.student_id}\n"
                    f"Имя: {st.full_name}\n"
                    f"Группа: {st.group}\n"
                    f"Статус: {state}\n"
                    f"Регистрация: {st.registered_at.strftime('%Y-%m-%d %H:%M')}"
                )
            case "deactivate" if len(rest) == 1:
                st = self._service.deactivate_student(rest[0])
                return f"Студент {st.student_id} деактивирован."
            case "activate" if len(rest) == 1:
                st = self._service.activate_student(rest[0])
                return f"Студент {st.student_id} активирован."
            case "search" if len(rest) >= 1:
                found = self._service.search_students(" ".join(rest))
                if not found:
                    return "Студенты не найдены."
                return "\n".join(f"{st.student_id} | {st.full_name} | {st.group}" for st in found)
            case _:
                raise CommandError("Некорректные аргументы для команды student")

    def _cmd_lab(self, args: list[str]) -> str:
        if not args:
            raise CommandError("Укажите подкоманду lab: add, list, show, search")

        sub = args[0].lower()
        rest = args[1:]
        match sub:
            case "add" if len(rest) in {5, 6}:
                lab_id, title, max_raw, date_raw, tags_raw = rest[:5]
                description = rest[5] if len(rest) == 6 else ""
                max_score = _parse_float(max_raw, "max_score")
                deadline = _parse_date(date_raw)
                tags = [t for t in tags_raw.split(",") if t.strip()]
                lab = self._service.add_lab(
                    laboratory_id=lab_id,
                    title=title,
                    max_score=max_score,
                    deadline=deadline,
                    tags=tags,
                    description=description,
                )
                return f"Лабораторная работа {lab.laboratory_id} добавлена."
            case "list" if not rest:
                labs = self._service.list_labs()
                if not labs:
                    return "Лабораторные работы не добавлены."
                lines = []
                for lab in labs:
                    dl = lab.deadline.isoformat() if lab.deadline else "-"
                    tags_str = ", ".join(sorted(lab.tags)) if lab.tags else "-"
                    lines.append(
                        f"{lab.laboratory_id} | {lab.title} | макс: {lab.max_score:g} | "
                        f"дедлайн: {dl} | теги: {tags_str}"
                    )
                return "\n".join(lines)
            case "show" if len(rest) == 1:
                lab = self._service.get_lab(rest[0])
                dl = lab.deadline.isoformat() if lab.deadline else "не задан"
                tags_str = ", ".join(sorted(lab.tags)) if lab.tags else "нет"
                desc = lab.description or "нет"
                return (
                    f"ID: {lab.laboratory_id}\n"
                    f"Название: {lab.title}\n"
                    f"Описание: {desc}\n"
                    f"Макс. балл: {lab.max_score:g}\n"
                    f"Дедлайн: {dl}\n"
                    f"Теги: {tags_str}"
                )
            case "search" if len(rest) >= 1:
                found = self._service.search_labs(" ".join(rest))
                if not found:
                    return "Лабораторные работы не найдены."
                return "\n".join(
                    f"{lab.laboratory_id} | {lab.title} | теги: {', '.join(sorted(lab.tags))}"
                    for lab in found
                )
            case _:
                raise CommandError("Некорректные аргументы для команды lab")

    def _cmd_submit(self, args: list[str]) -> str:
        if len(args) not in {3, 4}:
            raise CommandError('Использование: submit <student_id> <lab_id> <score> ["комментарий"]')
        student_id, lab_id, score_raw = args[:3]
        comment = args[3] if len(args) == 4 else ""
        score = _parse_float(score_raw, "score")
        submission = self._service.submit(student_id, lab_id, score, comment=comment)
        return f"Сохранена попытка № {submission.attempt}."

    def _cmd_submission(self, args: list[str]) -> str:
        if not args:
            raise CommandError("Укажите подкоманду submission: accept или reject")
        sub = args[0].lower()
        rest = args[1:]
        match sub:
            case "accept" if len(rest) == 3:
                attempt = _parse_int(rest[2], "attempt")
                self._service.accept_submission(rest[0], rest[1], attempt)
                return "Попытка принята."
            case "reject" if len(rest) in {3, 4}:
                attempt = _parse_int(rest[2], "attempt")
                reason = rest[3] if len(rest) == 4 else ""
                self._service.reject_submission(rest[0], rest[1], attempt, reason=reason)
                return "Попытка отклонена."
            case _:
                raise CommandError("Некорректные аргументы для команды submission")

    def _cmd_history(self, args: list[str]) -> str:
        if len(args) != 1:
            raise CommandError("Использование: history <student_id>")
        items = list(self._service.history(args[0]))
        if not items:
            return f"У студента {args[0]} пока нет попыток."
        lines = []
        for s in items:
            ts = s.submitted_at.strftime("%Y-%m-%d %H:%M")
            note = f" | {s.comment}" if s.comment else ""
            lines.append(
                f"[{ts}] {s.laboratory_id} | попытка #{s.attempt} | "
                f"{s.score:g}/{s.max_score:g} | {s.status}{note}"
            )
        return "\n".join(lines)

    def _cmd_report(self, args: list[str]) -> str:
        if not args:
            raise CommandError("Укажите вид отчета: student, group, lab, missing")
        sub = args[0].lower()
        rest = args[1:]
        match sub:
            case "student" if len(rest) == 1:
                data = self._service.student_report(rest[0])
                st = data["student"]
                lines = [
                    st.full_name,
                    f"Выполнено работ: {data['completed_labs']}/{data['total_labs']}",
                    f"Лучший результат: {data['best_overall']:.2f}/{data['best_overall_max']:g}",
                    f"Средний балл по попыткам: {data['mean_score']:.2f} (попыток: {data['attempts_count']})",
                ]
                for item in data["per_lab"]:
                    best_str = f"{item['best_score']:.2f}" if item["best_score"] is not None else "нет сдач"
                    lines.append(
                        f"  - {item['laboratory_id']} ({item['title']}): {best_str}/{item['max_score']:g}, попыток: {item['attempts']}"
                    )
                if data["missing_labs"]:
                    missing_ids = ", ".join(lab.laboratory_id for lab in data["missing_labs"])
                    lines.append(f"Несданные работы: {missing_ids}")
                return "\n".join(lines)

            case "group" if not rest:
                data = self._service.group_report()
                lines = [
                    f"Отчет по курсу «{data['course_title']}»",
                    f"Студентов: {data['total_students']} (активных: {data['active_students']}), работ: {data['total_labs']}, попыток: {data['total_attempts']}",
                    f"Средний балл группы (по лучшим результатам): {data['group_mean']:.2f}",
                    "Распределение попыток по диапазонам (%):",
                ]
                for bucket, count in data["distribution"].items():
                    lines.append(f"  {bucket}: {count}")
                if data["leaders"]:
                    leaders_str = ", ".join(
                        f"{st.full_name} ({score:.2f})" for st, score in data["leaders"]
                    )
                    lines.append(f"Лидер(ы): {leaders_str}")
                return "\n".join(lines)

            case "lab" if len(rest) == 1:
                data = self._service.lab_report(rest[0])
                lab = data["lab"]
                lines = [
                    f"Лабораторная работа {lab.laboratory_id}: {lab.title}",
                    f"Попыток: {data['attempts_count']} (уникальных студентов: {data['unique_students']})",
                    f"Статусы: accepted={data['accepted']}, rejected={data['rejected']}, submitted={data['submitted']}",
                    f"Баллы: среднее={data['mean_score']:.2f}, мин={data['min_score']:.2f}, макс={data['max_score']:.2f}",
                    "Распределение (%): "
                    + ", ".join(f"{k}: {v}" for k, v in data["distribution"].items()),
                ]
                return "\n".join(lines)

            case "missing" if not rest:
                entries = self._service.missing_report()
                if not entries:
                    return "У всех студентов сданы все лабораторные работы."
                return "\n".join(
                    f"{st.student_id} ({st.full_name}): {', '.join(lab.laboratory_id for lab in labs)}"
                    for st, labs in entries
                )
            case _:
                raise CommandError("Некорректные аргументы для команды report")

    def _cmd_top(self, args: list[str]) -> str:
        if len(args) > 1:
            raise CommandError("Использование: top [N]")
        limit = _parse_int(args[0], "limit") if args else 5
        ranked = self._service.top_students(limit=limit)
        if not ranked:
            return "Пока нет данных для формирования рейтинга."
        lines = [
            f"{idx}. {st.student_id} ({st.full_name}, {st.group}) — {score:.2f}"
            for idx, (st, score) in enumerate(ranked, 1)
        ]
        leaders = self._service.leaders()
        if len(leaders) > 1:
            names = ", ".join(st.full_name for st, _ in leaders)
            lines.append(f"Лидеры (равный балл {leaders[0][1]:.2f}): {names}")
        return "\n".join(lines)

    def _cmd_import(self, args: list[str]) -> str:
        if len(args) != 2:
            raise CommandError("Использование: import <students|submissions> <путь>")
        kind, raw_path = args[0].lower(), Path(args[1])
        match kind:
            case "students":
                accepted, errors = self._service.import_students(raw_path)
            case "submissions":
                accepted, errors = self._service.import_submissions(raw_path)
            case _:
                raise CommandError("Импорт поддерживает только students или submissions")

        lines = [f"Импорт завершен: принято {accepted}, отклонено {len(errors)}."]
        lines.extend(f"  - {err}" for err in errors)
        return "\n".join(lines)

    def _cmd_export(self, args: list[str]) -> str:
        if len(args) != 2:
            raise CommandError("Использование: export <json|csv> <путь>")
        fmt, raw_path = args[0].lower(), Path(args[1])
        match fmt:
            case "json":
                self._service.export_json(raw_path)
            case "csv":
                self._service.export_csv(raw_path)
            case _:
                raise CommandError("Экспорт поддерживает только форматы json или csv")
        return f"Данные экспортированы в {raw_path}."

    def _cmd_save(self, args: list[str]) -> str:
        if args:
            raise CommandError("Команда save не принимает аргументов")
        self._service.save()
        return "Данные сохранены."

    def _cmd_snapshot(self, args: list[str]) -> str:
        if len(args) != 1:
            raise CommandError("Использование: snapshot <create|restore>")
        match args[0].lower():
            case "create":
                self._service.create_snapshot()
                return "Снимок состояния создан."
            case "restore":
                self._service.restore_snapshot()
                return "Состояние восстановлено из снимка."
            case _:
                raise CommandError("Подкоманды snapshot: create или restore")

    def _cmd_undo(self, args: list[str]) -> str:
        if args:
            raise CommandError("Команда undo не принимает аргументов")
        self._service.undo()
        return "Последнее изменение отменено."

    def _cmd_memory(self, args: list[str]) -> str:
        if not args:
            m = self._service.memory_summary()
            return "\n".join(
                [
                    f"Студенты: {m['students_count']}",
                    f"Работы: {m['labs_count']}",
                    f"Попытки: {m['submissions_count']}",
                    f"Снимки undo: {m['undo_snapshots']}",
                    (
                        f"getsizeof: students={m['students_dict_bytes']} B, "
                        f"labs={m['labs_dict_bytes']} B, submissions={m['submissions_tuple_bytes']} B"
                    ),
                    f"Текущая память: {m['current_kb']:.2f} KB",
                    f"Пиковая память: {m['peak_kb']:.2f} KB",
                ]
            )
        if args == ["profile"]:
            p = self._service.memory_profile()
            return "\n".join(
                [
                    f"Профилирование отчета ({p['sample_size']} записей):",
                    (
                        f"  Список:    контейнер={p['list_container_bytes']} B, "
                        f"текущая={p['list_current_kb']:.2f} KB, пиковая={p['list_peak_kb']:.2f} KB"
                    ),
                    (
                        f"  Генератор: объект={p['gen_object_bytes']} B, "
                        f"текущая={p['gen_current_kb']:.2f} KB, пиковая={p['gen_peak_kb']:.2f} KB"
                    ),
                ]
            )
        raise CommandError("Использование: memory или memory profile")


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI-приложения CourseTracker."""
    args = argv if argv is not None else sys.argv[1:]
    state_path = Path(args[0]) if args else DEFAULT_STATE_PATH
    log_path = state_path.parent / "course_tracker.log"
    configure_logging(log_path)

    service = CourseService(state_path=state_path)
    if state_path.exists():
        try:
            service.load()
        except CourseTrackerError as exc:
            print(f"Предупреждение при загрузке состояния: {exc}", file=sys.stderr)

    cli = CourseTrackerCLI(service)
    return cli.run()
