"""Консольный интерфейс приложения CourseTracker."""

import shlex
import sys
from datetime import date
from pathlib import Path

from course_tracker.decorators import configure_logging
from course_tracker.exceptions import CommandError, CourseTrackerError
from course_tracker.services import CourseService

DEFAULT_STATE_PATH = Path("data/state.json")
GROUP_COMMANDS = {"student", "lab", "submission", "report", "import", "export", "snapshot"}

HELP_TEXT = """Доступные команды CourseTracker:
  help / exit
  student add <id> "<фио>" <группа>
  student list [id|name|group] | show <id> | search <запрос>
  student activate <id> | deactivate <id>
  lab add <id> "<назв>" <макс> <YYYY-MM-DD> <теги> ["<описание>"]
  lab list | show <id> | search <запрос>
  submit <student_id> <lab_id> <балл> ["<комм>"]
  submission accept <student_id> <lab_id> <попытка>
  submission reject <student_id> <lab_id> <попытка> ["<причина>"]
  history <student_id>
  report student <id> | report group | report lab <id> | report missing
  top [N]
  import students <путь.csv> | import submissions <путь.csv>
  export json <путь.json> | export csv <путь.csv> | save
  snapshot create | snapshot restore | undo
  memory | memory profile

Пример:
  student add s001 "Анна Смирнова" P3120
  lab add lab_01 "Базовые типы" 100 2026-10-15 python,types
  submit s001 lab_01 87.5 "Первая попытка\""""


def split_command_line(line: str) -> list[str]:
    """Разбирает строку команды с кавычками и Windows-путями."""
    # posix=False сохраняет обратные слеши '\' в путях Windows
    tokens = []
    for token in shlex.split(line, posix=False):
        if len(token) >= 2 and token[0] == token[-1] and token[0] in ('"', "'"):
            token = token[1:-1]
        tokens.append(token)
    return tokens


def _to_float(raw: str, label: str) -> float:
    try:
        return float(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалось число для {label}: {raw}") from exc


def _to_int(raw: str, label: str) -> int:
    try:
        return int(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалось целое число для {label}: {raw}") from exc


def _to_date(raw: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise CommandError(f"Ожидалась дата YYYY-MM-DD: {raw}") from exc


def _print_student_report(data: dict) -> None:
    print(data["student"].full_name)
    print(f"Выполнено работ: {data['completed_labs']}/{data['total_labs']}")
    print(f"Лучший результат: {data['best_overall']:.2f}/{data['best_overall_max']:g}")
    print(f"Средний балл по попыткам: {data['mean_score']:.2f} (попыток: {data['attempts_count']})")
    for item in data["per_lab"]:
        best = f"{item['best_score']:.2f}" if item["best_score"] is not None else "нет сдач"
        print(
            f"  - {item['laboratory_id']} ({item['title']}): {best}/{item['max_score']:g}, попыток: {item['attempts']}"
        )
    if data["missing_labs"]:
        print("Несданные работы:", ", ".join(lab.laboratory_id for lab in data["missing_labs"]))


def _print_group_report(data: dict) -> None:
    print(f"Отчет по курсу '{data['course_title']}'")
    print(
        f"Студентов: {data['total_students']} (активных: {data['active_students']}), "
        f"работ: {data['total_labs']}, попыток: {data['total_attempts']}"
    )
    print(f"Средний балл группы (по лучшим результатам): {data['group_mean']:.2f}")
    print("Распределение попыток по диапазонам (%):")
    for bucket, count in data["distribution"].items():
        print(f"  {bucket}: {count}")
    if data["leaders"]:
        leaders_str = ", ".join(f"{st.full_name} ({sc:.2f})" for st, sc in data["leaders"])
        print(f"Лидер(ы): {leaders_str}")


def _print_lab_report(data: dict) -> None:
    lab = data["lab"]
    print(f"Лабораторная работа {lab.laboratory_id}: {lab.title}")
    print(f"Попыток: {data['attempts_count']} (уникальных студентов: {data['unique_students']})")
    print(f"Статусы: accepted={data['accepted']}, rejected={data['rejected']}, submitted={data['submitted']}")
    print(f"Баллы: среднее={data['mean_score']:.2f}, мин={data['min_score']:.2f}, макс={data['max_score']:.2f}")
    print("Распределение (%):", ", ".join(f"{k}: {v}" for k, v in data["distribution"].items()))


def handle_command(service: CourseService, line: str) -> bool:
    """Разбирает и выполняет одну команду. Возвращает False для выхода."""
    stripped = line.strip()
    if not stripped:
        return True

    try:
        parts = split_command_line(stripped)
    except ValueError as exc:
        raise CommandError(f"Ошибка разбора кавычек: {exc}") from exc

    parts[0] = parts[0].lower()
    if len(parts) > 1 and parts[0] in GROUP_COMMANDS:
        parts[1] = parts[1].lower()

    match parts:
        case ["help"]:
            print(HELP_TEXT)

        case ["exit"]:
            if service.state_path is not None:
                service.save()
            print("Работа завершена.")
            return False

        case ["student", "add", student_id, full_name, group]:
            st = service.add_student(student_id, full_name, group)
            print(f"Студент {st.student_id} добавлен.")

        case ["student", "list", *rest] if len(rest) <= 1:
            students = service.list_students(rest[0].lower() if rest else "id")
            if not students:
                print("Список студентов пуст.")
            for st in students:
                state = "активен" if st.is_active else "деактивирован"
                print(f"{st.student_id} | {st.full_name} | {st.group} | {state}")

        case ["student", "show", student_id]:
            st = service.get_student(student_id)
            state = "активен" if st.is_active else "деактивирован"
            print(f"ID: {st.student_id}\nИмя: {st.full_name}\nГруппа: {st.group}\nСтатус: {state}")
            print(f"Регистрация: {st.registered_at.strftime('%Y-%m-%d %H:%M')}")

        case ["student", "deactivate", student_id]:
            st = service.deactivate_student(student_id)
            print(f"Студент {st.student_id} деактивирован.")

        case ["student", "activate", student_id]:
            st = service.activate_student(student_id)
            print(f"Студент {st.student_id} активирован.")

        case ["student", "search", *words] if words:
            found = service.search_students(" ".join(words))
            if not found:
                print("Студенты не найдены.")
            for st in found:
                print(f"{st.student_id} | {st.full_name} | {st.group}")

        case ["lab", "add", lab_id, title, max_raw, date_raw, tags_raw, *rest] if len(rest) <= 1:
            lab = service.add_lab(
                laboratory_id=lab_id,
                title=title,
                max_score=_to_float(max_raw, "max_score"),
                deadline=_to_date(date_raw),
                tags=[t for t in tags_raw.split(",") if t.strip()],
                description=rest[0] if rest else "",
            )
            print(f"Лабораторная работа {lab.laboratory_id} добавлена.")

        case ["lab", "list"]:
            labs = service.list_labs()
            if not labs:
                print("Лабораторные работы не добавлены.")
            for lab in labs:
                dl = lab.deadline.isoformat() if lab.deadline else "-"
                tags_str = ", ".join(sorted(lab.tags)) if lab.tags else "-"
                print(f"{lab.laboratory_id} | {lab.title} | макс: {lab.max_score:g} | дедлайн: {dl} | теги: {tags_str}")

        case ["lab", "show", lab_id]:
            lab = service.get_lab(lab_id)
            dl = lab.deadline.isoformat() if lab.deadline else "не задан"
            tags_str = ", ".join(sorted(lab.tags)) if lab.tags else "нет"
            print(
                f"ID: {lab.laboratory_id}\nНазвание: {lab.title}\n"
                f"Описание: {lab.description or 'нет'}\nМакс. балл: {lab.max_score:g}\n"
                f"Дедлайн: {dl}\nТеги: {tags_str}"
            )

        case ["lab", "search", *words] if words:
            found = service.search_labs(" ".join(words))
            if not found:
                print("Лабораторные работы не найдены.")
            for lab in found:
                print(f"{lab.laboratory_id} | {lab.title} | теги: {', '.join(sorted(lab.tags))}")

        case ["submit", student_id, lab_id, score_raw, *rest] if len(rest) <= 1:
            sub = service.submit(student_id, lab_id, _to_float(score_raw, "score"), rest[0] if rest else "")
            print(f"Сохранена попытка № {sub.attempt}.")

        case ["submission", "accept", student_id, lab_id, attempt_raw]:
            service.accept_submission(student_id, lab_id, _to_int(attempt_raw, "attempt"))
            print("Попытка принята.")

        case ["submission", "reject", student_id, lab_id, attempt_raw, *rest] if len(rest) <= 1:
            service.reject_submission(
                student_id, lab_id, _to_int(attempt_raw, "attempt"), rest[0] if rest else ""
            )
            print("Попытка отклонена.")

        case ["history", student_id]:
            items = list(service.history(student_id))
            if not items:
                print(f"У студента {student_id} пока нет попыток.")
            for s in items:
                ts = s.submitted_at.strftime("%Y-%m-%d %H:%M")
                note = f" | {s.comment}" if s.comment else ""
                print(f"[{ts}] {s.laboratory_id} | попытка #{s.attempt} | {s.score:g}/{s.max_score:g} | {s.status}{note}")

        case ["report", "student", student_id]:
            _print_student_report(service.student_report(student_id))

        case ["report", "group"]:
            _print_group_report(service.group_report())

        case ["report", "lab", lab_id]:
            _print_lab_report(service.lab_report(lab_id))

        case ["report", "missing"]:
            entries = service.missing_report()
            if not entries:
                print("У всех студентов сданы все лабораторные работы.")
            for st, labs in entries:
                print(f"{st.student_id} ({st.full_name}): {', '.join(lab.laboratory_id for lab in labs)}")

        case ["top", *rest] if len(rest) <= 1:
            limit = _to_int(rest[0], "limit") if rest else 5
            ranked = service.top_students(limit=limit)
            if not ranked:
                print("Пока нет данных для формирования рейтинга.")
            else:
                for idx, (st, score) in enumerate(ranked, 1):
                    print(f"{idx}. {st.student_id} ({st.full_name}, {st.group}) - {score:.2f}")
                leaders = service.leaders()
                if len(leaders) > 1:
                    names = ", ".join(st.full_name for st, _ in leaders)
                    print(f"Лидеры (равный балл {leaders[0][1]:.2f}): {names}")

        case ["import", "students", raw_path]:
            accepted, errors = service.import_students(Path(raw_path))
            print(f"Импорт завершен: принято {accepted}, отклонено {len(errors)}.")
            for err in errors:
                print(f"  - {err}")

        case ["import", "submissions", raw_path]:
            accepted, errors = service.import_submissions(Path(raw_path))
            print(f"Импорт завершен: принято {accepted}, отклонено {len(errors)}.")
            for err in errors:
                print(f"  - {err}")

        case ["export", "json", raw_path]:
            service.export_json(Path(raw_path))
            print(f"Данные экспортированы в {raw_path}.")

        case ["export", "csv", raw_path]:
            service.export_csv(Path(raw_path))
            print(f"Данные экспортированы в {raw_path}.")

        case ["save"]:
            service.save()
            print("Данные сохранены.")

        case ["snapshot", "create"]:
            service.create_snapshot()
            print("Снимок состояния создан.")

        case ["snapshot", "restore"]:
            service.restore_snapshot()
            print("Состояние восстановлено из снимка.")

        case ["undo"]:
            service.undo()
            print("Последнее изменение отменено.")

        case ["memory"]:
            m = service.memory_summary()
            print(f"Студенты: {m['students_count']}\nРаботы: {m['labs_count']}\nПопытки: {m['submissions_count']}")
            print(f"Снимки undo: {m['undo_snapshots']}")
            print(
                f"getsizeof: students={m['students_dict_bytes']} B, "
                f"labs={m['labs_dict_bytes']} B, submissions={m['submissions_tuple_bytes']} B"
            )
            print(f"Текущая память: {m['current_kb']:.2f} KB\nПиковая память: {m['peak_kb']:.2f} KB")

        case ["memory", "profile"]:
            p = service.memory_profile()
            print(f"Профилирование отчета ({p['sample_size']} записей):")
            print(f"  Список:    контейнер={p['list_container_bytes']} B, текущая={p['list_current_kb']:.2f} KB, пиковая={p['list_peak_kb']:.2f} KB")
            print(f"  Генератор: объект={p['gen_object_bytes']} B, текущая={p['gen_current_kb']:.2f} KB, пиковая={p['gen_peak_kb']:.2f} KB")

        case _:
            raise CommandError("Неизвестная команда или неверные аргументы. Введите help.")

    return True


def main() -> int:
    """Точка входа консольного приложения CourseTracker."""
    args = sys.argv[1:]
    state_path = Path(args[0]) if args else DEFAULT_STATE_PATH
    configure_logging(state_path.parent / "course_tracker.log")

    service = CourseService(state_path=state_path)
    if state_path.exists():
        try:
            service.load()
        except CourseTrackerError as exc:
            print(f"Предупреждение при загрузке состояния: {exc}", file=sys.stderr)

    print("CourseTracker 1.0")
    print("Введите help для просмотра команд.\n")

    while True:
        try:
            line = input("course-tracker> ")
        except (EOFError, KeyboardInterrupt):
            print()
            handle_command(service, "exit")
            break

        try:
            if not handle_command(service, line):
                break
        except CourseTrackerError as exc:
            print(f"Ошибка: {exc}")

    return 0
