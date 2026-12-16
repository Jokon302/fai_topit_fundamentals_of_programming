# Отчёт по лабораторной работе №5
**Итоговое консольное приложение «CourseTracker»**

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
        +activate() None
        +deactivate() None
    }

    class LaboratoryWork {
        +laboratory_id: str
        +title: str
        +description: str
        +max_score: float
        +deadline: date | None
        +tags: frozenset~str~
    }

    class Submission {
        +student_id: str
        +laboratory_id: str
        +attempt: int
        +score: float
        +submitted_at: datetime
        +comment: str
        +status: str
        +accept() None
        +reject(reason: str) None
    }

    class Course {
        -_title: str
        -_students: dict~str, Student~
        -_labs: dict~str, LaboratoryWork~
        -_submissions: list~Submission~
        +add_student(student: Student) Student
        +add_lab(lab: LaboratoryWork) LaboratoryWork
        +record_submission(...) Submission
        +best_score(student_id, lab_id) float | None
        +missing_labs(student_id) list~LaboratoryWork~
        +__len__() int
        +__contains__(student_id) bool
        +__iter__() Iterator~Student~
    }

    class SubmissionHistoryView {
        -_course: Course
        -_student_id: str | None
        +__iter__() SubmissionHistoryIterator
    }

    class SubmissionHistoryIterator {
        -_submissions: tuple~Submission~
        -_index: int
        +__iter__() SubmissionHistoryIterator
        +__next__() Submission
    }

    class CourseService {
        -_course: Course
        -_undo_stack: list~Course~
        -_manual_snapshot: Course | None
        +transaction() Iterator~Course~
        +create_snapshot() None
        +restore_snapshot() None
        +undo() None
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
    CourseTrackerCLI --> CourseService : делегирует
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

Граница ответственности: `cli.py` отвечает только за разбор ввода (`split_command_line` на базе `shlex`), форматирование текста ответа и перехват `CourseTrackerError`; все вычисления, инварианты, транзакции и работа с диском сосредоточены в `services.py`, `models.py`, `iterators.py` и `storage.py`.

---

## 2. Коллекции и алгоритмы

### Обоснование выбора коллекций

| Где используется | Коллекция | Почему выбрана |
|---|---|---|
| `Course._students`, `Course._labs` | `dict[str, Student]`, `dict[str, LaboratoryWork]` | Поиск по уникальному идентификатору и проверка дублей работают за `O(1)` в среднем; порядок регистрации сохраняется. |
| `Course._submissions` | `list[Submission]` | Сохраняет хронологию поступлений попыток за `O(1)` амортизированно на `append`, допускает простой срез и индексацию в `SubmissionHistoryIterator`. |
| `LaboratoryWork.tags` | `frozenset[str]` | Автоматически исключает дубликаты после нормализации в нижний регистр, дает быструю проверку принадлежности и защищает набор тегов от внешнего изменения. |
| `Course.submissions`, свойства выдачи | `tuple`, `dict(...)` копия | Предотвращает неконтролируемую мутацию внутренних структур из внешнего кода. |
| `CourseService._undo_stack` | `list[Course]` | Поведение стека LIFO: добавление снимка `append()` и откат `pop()` за `O(1)`. |

### Псевдокод и сложность двух алгоритмов

**Алгоритм 1: формирование списка несданных работ (`Course.missing_labs`)**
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
- **Время:** `O(P + L)`, где `P` — общее число попыток в курсе, `L` — количество лабораторных работ (проверка `lab_id not in submitted_ids` по множеству занимает `O(1)` в среднем).
- **Дополнительная память:** `O(L)` для множества `submitted_ids` и итогового списка.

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
- **Время:** `O(S * (P + L) + S log S)`, где `S` — число студентов, `P` — число попыток, `L` — число работ; сортировка Timsort занимает `O(S log S)`.
- **Дополнительная память:** `O(S)` под список `scored`.

---

## 3. Ссылочная модель, снимки и память

### Схема ссылок текущего состояния и снимка

При вызове `snapshot create` и внутри контекстного менеджера `transaction()` используется `copy.deepcopy(self._course)`:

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

Обе ветки графа объектов полностью независимы в памяти: изменение статуса попытки, деактивация студента или добавление новых записей в `self._course` не затрагивают объекты внутри `self._manual_snapshot`. При `restore_snapshot()` в `self._course` помещается ещё одна глубокая копия `copy.deepcopy(self._manual_snapshot)`, чтобы повторный откат к снимку оставался корректным.

### Сравнение памяти списка и генератора (`memory` и `memory profile`)

Фактический вывод команды `memory` после добавления 4 студентов, 2 работ и 5 попыток:
```text
Студенты: 4
Работы: 2
Попытки: 5
Снимки undo: 13
getsizeof: students=184 B, labs=184 B, submissions=88 B
Текущая память: 1.86 KB
Пиковая память: 2.73 KB
```

Фактический вывод команды `memory profile` на `20 000` строк отчета:

| Вариант построения отчета | Размер контейнера / объекта (`sys.getsizeof`) | Текущая память (`tracemalloc`) | Пиковая память (`tracemalloc`) |
|---|---:|---:|---:|
| Список (`list` из 20 000 строк) | 173 016 B | 0.45 KB | 3 156.64 KB |
| Генератор (`generator`) | 280 B | 0.46 KB | 1.26 KB |

Генератор расходует примерно в **2505 раз** меньше пиковой памяти, поскольку формирует и отдаёт по одной строке без хранения всей коллекции в оперативной памяти.

---

## 4. Исключения, хранение и транзакции

### Иерархия исключений (`exceptions.py`)

```text
Exception
└── CourseTrackerError
    ├── ValidationError   (пустой ID/пробелы, score вне [0, max_score], неверный статус)
    ├── NotFoundError     (отсутствующие студент, работа, попытка, пустой стек undo)
    ├── DuplicateError    (повторный student_id или laboratory_id)
    ├── StorageError      (ошибка чтения/записи JSON/CSV, битый формат файла)
    └── CommandError      (неизвестная команда CLI, ошибка аргументов или кавычек)
```

- В обычном интерактивном режиме `cli.py` перехватывает базовый `CourseTrackerError` и выводит сообщение без падения приложения.
- При CSV-импорте (`import_students_csv`, `import_submissions_csv`) ошибки конкретной строки (`CourseTrackerError`, `ValueError`) фиксируются с номером строки, а обработка остальных строк продолжается.

### Атомарное сохранение и транзакционный откат

1. **Атомарная запись (`storage.atomic_write_text`):** данные сначала записываются во временный файл `.<name>.*.tmp` в том же каталоге, сбрасываются на диск через `flush()` и `os.fsync()`, и только затем заменяют целевой файл через `os.replace(tmp_path, path)`. Если запись прервётся, старый `state.json` останется целым, а временный файл удаляется в обработчике ошибок.
2. **Транзакция (`CourseService.transaction()`):** перед выполнением блока `with` сохраняет `backup = copy.deepcopy(self._course)`. При любом исключении внутри блока автоматически восстанавливает `self._course = backup` и пробрасывает исключение дальше. В тесте `test_transaction_rolls_back_on_error_and_snapshot_is_independent` показано, что при ошибке на втором действии (`score=250.0`) первое действие (`add_student("s099", ...)`) тоже полностью откатывается.

---

## 5. Тестирование и исправленные дефекты

### Модульные и интеграционные проверки

> Примечание: в локальной офлайн-среде пакет `pytest` не установлен, поэтому все 17 тест-кейсов из `tests/test_models.py` и `tests/test_services.py` были прогнаны прямым Python-раннером с проверкой `assert`, параметризации и перехвата ожидаемых исключений (для запуска через `pytest` после установки зависимостей файлы тестов готовы без изменений). Дополнительно выполнен сквозной прогон CLI `python -m course_tracker` в двух последовательных процессах.

| Группа / файл | Проверено сценариев | Результат |
|---|---:|---|
| `tests/test_models.py` (инварианты `Student`, `LaboratoryWork`, `Submission`, `Course`) | 10 | Пройдено |
| `tests/test_services.py` (попытки, среднее, несданные, лидеры, итераторы, откат транзакции, поиск) | 7 | Пройдено |
| Сквозной CLI-сценарий 1 (все команды `student`, `lab`, `submit`, `import`, `export`, `report`, `snapshot`, `undo`, `memory`) | 37 команд | Пройдено |
| Сквозной CLI-сценарий 2 (повторный запуск и загрузка сохранённого `state.json`) | 3 команды | Пройдено |

### Два найденных и исправленных дефекта

1. **Потеря обратных слешей в путях Windows при разборе команд (`cli.py`):**
   - *Как проявился:* при сквозном тестировании команда `import students c:\itmo\...\data\students.csv` завершилась ошибкой `Файл импорта не найден: c:itmo...datastudents.csv`, потому что стандартный `shlex.split()` по умолчанию работает в режиме `posix=True` и воспринимает `\` как экранирование символа.
   - *Исправление:* написана функция `split_command_line()` на базе `shlex.shlex(line, posix=False)` с `whitespace_split = True` и аккуратным снятием внешних парных кавычек. После правки импорт и экспорт путей Windows с `\` и пробелами в кавычках заработали корректно.
2. **Жёсткий максимум `/100` в карточке студента и общий путь лога (`services.py`, `cli.py`):**
   - *Как проявился:* `report student` всегда печатал `/100` вне зависимости от `max_score` работы, а при запуске с отдельным файлом состояния лог всё равно писался в фиксированный `data/course_tracker.log`.
   - *Исправление:* в `student_report()` добавлено поле `best_overall_max` по фактическому максимуму работы, а файл журнала в `main()` привязан к каталогу выбранного `state_path` (`state_path.parent / "course_tracker.log"`).

---

## Выводы

В **CourseTracker** объединены все разделы курса:
- **Типы и инварианты** защищают корректность сущностей сразу при создании в `__post_init__()` и методах `Course`.
- **Ссылочная модель и `copy.deepcopy`** обеспечивают независимость снимков, откат по `undo` и безопасность транзакций.
- **Коллекции и алгоритмы** (`dict`, `frozenset`, `list`, `tuple`, сортировка рейтинга и поиск несданных работ) дают предсказуемую сложность операций.
- **Итераторы и генераторы** позволяют лениво фильтровать студентов/работы, многократно обходить `SubmissionHistoryView` и экономить память в ~2500 раз на отчётах.
- **Исключения, файловый ввод-вывод, декоратор логирования и модульные тесты** делают консольное приложение устойчивым к ошибочным командам, сбоям записи и некорректным строкам импорта.
