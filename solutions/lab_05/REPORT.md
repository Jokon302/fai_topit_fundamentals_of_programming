# Отчет по лабораторной работе №5
**Итоговое консольное приложение "CourseTracker"**

Среда: Python 3.15.0, Windows

---

## 1. Архитектура приложения

### Диаграмма классов

```mermaid
classDiagram
    class Student {
        +student_id: str
        +full_name: str
        +group: str
        +registered_at: datetime
        +is_active: bool
        +activate()
        +deactivate()
    }

    class LaboratoryWork {
        +laboratory_id: str
        +title: str
        +description: str
        +max_score: float
        +deadline: date | None
        +tags: frozenset
    }

    class Submission {
        +student_id: str
        +laboratory_id: str
        +attempt: int
        +score: float
        +submitted_at: datetime
        +comment: str
        +status: str
        +accept()
        +reject(reason: str)
    }

    class Course {
        -_title: str
        -_students: dict
        -_labs: dict
        -_submissions: list
        +add_student(student: Student) Student
        +add_lab(lab: LaboratoryWork) LaboratoryWork
        +record_submission(...) Submission
        +best_score(student_id, lab_id) float | None
        +missing_labs(student_id) list
        +__len__() int
        +__contains__(student_id) bool
        +__iter__() Iterator
    }

    class SubmissionHistoryView {
        -_course: Course
        -_student_id: str | None
        +__iter__() SubmissionHistoryIterator
    }

    class SubmissionHistoryIterator {
        -_submissions: tuple
        -_index: int
        +__iter__() SubmissionHistoryIterator
        +__next__() Submission
    }

    class CourseService {
        -_course: Course
        -_undo_stack: list
        -_manual_snapshot: Course | None
        +transaction() Iterator
        +create_snapshot()
        +restore_snapshot()
        +undo()
        +student_report(student_id) dict
        +group_report() dict
        +memory_profile() dict
    }

    class CourseTrackerCLI {
        -_service: CourseService
        -_handlers: dict
        +execute_line(line: str) str | None
        +run() int
    }

    Course "1" *-- "0..*" Student : хранит
    Course "1" *-- "0..*" LaboratoryWork : содержит
    Course "1" *-- "0..*" Submission : регистрирует
    SubmissionHistoryView --> Course : читает
    SubmissionHistoryView ..> SubmissionHistoryIterator : создает
    CourseService "1" *-- "1" Course : управляет
    CourseTrackerCLI --> CourseService : вызывает
```

### Диаграмма зависимостей модулей

```mermaid
flowchart LR
    MAIN["__main__.py"] --> CLI["cli.py"]
    CLI --> SERVICES["services.py"]
    CLI --> DEC["decorators.py"]
    CLI --> EXC["exceptions.py"]
    SERVICES --> MODELS["models.py"]
    SERVICES --> ITER["iterators.py"]
    SERVICES --> STORAGE["storage.py"]
    SERVICES --> DEC
    SERVICES --> EXC
    STORAGE --> MODELS
    STORAGE --> EXC
    ITER --> MODELS
    MODELS --> EXC
```

`cli.py` отвечает только за чтение строк (`split_command_line`), печать ответа и перехват `CourseTrackerError`. Вся работа с данными, инвариантами, откатами и файлами вынесена в `services.py`, `models.py`, `iterators.py` и `storage.py`.

---

## 2. Коллекции и алгоритмы

### Выбор коллекций

| Где используется | Коллекция | Почему выбрана |
|---|---|---|
| `Course._students`, `Course._labs` | `dict` | Поиск по id и проверка на дубликат работают за `O(1)` в среднем, порядок добавления сохраняется. |
| `Course._submissions` | `list` | Хранит попытки в порядке сдачи, добавление в конец занимает `O(1)` амортизированно, удобно обходить по индексу в итераторе. |
| `LaboratoryWork.tags` | `frozenset` | Убирает повторы тегов после приведения к нижнему регистру, дает быструю проверку `in` и не дает менять теги снаружи. |
| `Course.submissions`, свойства выдачи | `tuple`, копия `dict` | Внешний код не может случайно поменять внутренние коллекции в обход методов курса. |
| `CourseService._undo_stack` | `list` | Работает как стек: сохранение через `append()` и откат через `pop()` идут за `O(1)`. |

### Псевдокод и сложность двух алгоритмов

**Алгоритм 1: поиск несданных работ (`Course.missing_labs`)**
```text
функция missing_labs(student_id):
    проверить существование student_id
    submitted_ids = пустое множество
    для каждой sub в _submissions:
        если sub.student_id == student_id:
            добавить sub.laboratory_id в submitted_ids
    result = []
    для каждой (lab_id, lab) в _labs:
        если lab_id не в submitted_ids:
            добавить lab в result
    вернуть result
```
- **Время:** `O(P + L)`, где `P` - общее число попыток в курсе, `L` - число лабораторных работ (проверка `not in submitted_ids` по множеству идет за `O(1)`).
- **Память:** `O(L)` под множество `submitted_ids` и итоговый список.

**Алгоритм 2: рейтинг студентов (`CourseService.top_students`)**
```text
функция top_students(limit):
    scored = []
    для каждого student в _course:
        subs = попытки(student.student_id)
        если subs пустой: продолжить
        bests = [лучший_балл(student, lab) по всем lab, где есть сдачи]
        best_avg = сумма(bests) / длина(bests)
        mean_all = среднее(subs)
        добавить (student, best_avg, mean_all) в scored
    отсортировать scored по (-best_avg, -mean_all, student_id)
    вернуть первые limit пар (student, round(best_avg, 2))
```
- **Время:** `O(S * (P + L) + S log S)`, где `S` - число студентов, `P` - число попыток, `L` - число работ.
- **Память:** `O(S)` под список `scored`.

---

## 3. Ссылки, снимки и память

### Схема ссылок текущего состояния и снимка

При `snapshot create` и внутри `transaction()` создается полная копия курса через `copy.deepcopy(self._course)`:

```text
self._course ──► [Course #1]
                   ├── _students    ──► { 's001': [Student #1] }
                   ├── _labs        ──► { 'lab_01': [LaboratoryWork #1] }
                   └── _submissions ──► [ [Submission #1], ... ]

self._manual_snapshot ──► [Course #2]  (после copy.deepcopy)
                            ├── _students    ──► { 's001': [Student #2] }
                            ├── _labs        ──► { 'lab_01': [LaboratoryWork #2] }
                            └── _submissions ──► [ [Submission #2], ... ]
```

Обе ветки в памяти не пересекаются: если изменить статус попытки, деактивировать студента или добавить новую запись в `self._course`, объекты внутри `self._manual_snapshot` не трогаются. В `restore_snapshot()` тоже берется новая копия снимка, чтобы к нему можно было вернуться повторно.

### Замеры памяти (`memory` и `memory profile`)

Вывод команды `memory` на курсе с 4 студентами, 2 работами и 5 попытками:
```text
Студенты: 4
Работы: 2
Попытки: 5
Снимки undo: 13
getsizeof: students=184 B, labs=184 B, submissions=88 B
Текущая память: 1.16 KB
Пиковая память: 2.00 KB
```

Вывод команды `memory profile` на `20 000` строках:

| Вариант построения отчета | `sys.getsizeof` | Текущая память | Пиковая память |
|---|---:|---:|---:|
| Список (`list` из 20 000 строк) | 173 016 B | 3 155.97 KB | 3 156.35 KB |
| Генератор (`generator`) | 280 B | 0.27 KB | 1.30 KB |

Пиковая память у генератора получилась примерно в **2428 раз** меньше, потому что строки формируются по одной и сразу суммируются, не оседая всем списком в оперативке.

---

## 4. Исключения, хранение и транзакции

### Иерархия исключений (`exceptions.py`)

```text
Exception
└── CourseTrackerError
    ├── ValidationError   (пустой id/пробелы, score вне [0, max_score], неверный статус)
    ├── NotFoundError     (нет студента, работы, попытки или пустой undo)
    ├── DuplicateError    (повторный student_id или laboratory_id)
    ├── StorageError      (ошибка чтения/записи JSON/CSV, неверный формат файла)
    └── CommandError      (неизвестная команда или неверные аргументы в CLI)
```

В интерактивном цикле `cli.py` перехватывается базовый `CourseTrackerError`, поэтому программа не падает при опечатках и неверных данных. При импорте CSV (`import_students_csv`, `import_submissions_csv`) ошибка в одной строке фиксируется с номером строки, а остальные строки продолжают загружаться.

### Атомарное сохранение и транзакционный откат

1. **Атомарная запись (`storage.atomic_write_text`):** текст сначала пишется во временный файл `.<name>.*.tmp` в той же папке, сбрасывается на диск через `flush()` и `os.fsync()`, и потом заменяет основной файл через `os.replace(tmp_path, path)`. Если запись оборвется на полпути, старый `state.json` не испортится.
2. **Транзакция (`CourseService.transaction()`):** перед входом в блок `with` делает `backup = copy.deepcopy(self._course)`. Если внутри блока падает любое исключение, `self._course` сразу возвращается к `backup`. В `test_transaction_rolls_back_on_error_and_snapshot_is_independent` проверено, что при ошибке на втором действии (`score=250.0`) добавленный до этого студент `s099` тоже откатывается.

---

## 5. Тестирование и исправленные дефекты

### Таблица проверенных сценариев

| Группа / модуль | Проверено сценариев | Результат |
|---|---:|---|
| `tests/test_models.py` (студенты, теги, диапазоны баллов, дубли, спец. методы курса) | 7 тестов (включая 4 плохих кейса) | Пройдено |
| `tests/test_services.py` (попытки, среднее, несданные, лидеры, итераторы, откат транзакции, поиск) | 7 тестов | Пройдено |
| Сквозная CLI-сессия 1 (команды `student`, `lab`, `submit`, `import`, `export`, `report`, `snapshot`, `undo`, `memory`) | 38 команд | Пройдено |
| Сквозная CLI-сессия 2 (повторный запуск и загрузка `state.json`) | 3 команды | Пройдено |

### Два найденных и исправленных дефекта

1. **Пропажа обратных слешей в путях Windows (`cli.py`):**
   - *Как проявился:* при передаче пути вида `C:\...\report.csv` стандартный `shlex.split()` в режиме `posix=True` считал `\` символом экранирования и просто вырезал его, из-за чего путь склеивался в одну строку без слешей.
   - *Как исправил:* написал `split_command_line()` на `shlex.shlex(line, posix=False)` с `whitespace_split = True` и снятием внешних кавычек. После этого пути Windows с `\` и пробелами в кавычках начали разбираться нормально.
2. **Жесткий максимум `/100` в отчете студента и общий путь лога (`services.py`, `cli.py`):**
   - *Как проявился:* в `report student` лучший результат всегда печатался как `/100`, даже если у лабораторной работы задан `max_score = 50`, а при запуске со своим файлом состояния лог все равно писался в `data/course_tracker.log`.
   - *Как исправил:* добавил в `student_report()` поле `best_overall_max` из фактического максимума выбранной работы, а в `main()` привязал лог-файл к папке `state_path.parent / "course_tracker.log"`.

---

## Выводы

На проекте **CourseTracker** получилось собрать в одной программе почти все темы курса: проверку инвариантов в `__post_init__()`, выбор коллекций (`dict`, `frozenset`, `list`, `tuple`), независимые снимки и откат через `copy.deepcopy`, свои итераторы и ленивые генераторы (с экономией памяти примерно в 2400 раз на большом отчете), иерархию исключений, декоратор логирования, атомарную запись файлов и модульные тесты. Самым полезным оказалось четко разделить слои: когда `cli.py` отвечает только за команды и вывод, а вся логика и транзакции сидят в `services.py` и `models.py`, приложение легко тестировать напрямую и без страха править отдельные части.
