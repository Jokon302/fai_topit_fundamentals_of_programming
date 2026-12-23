# CourseTracker - консольное приложение учета успеваемости

## Назначение приложения

**CourseTracker** - консольное приложение на Python для ведения учебного курса: добавления студентов и лабораторных работ, сохранения попыток сдачи, подсчета статистики и рейтинга, импорта/экспорта в CSV и JSON, отката изменений и замера памяти.

## Требования

- Python **3.11** или новее (проверено на Python 3.15.0, код работает только на стандартной библиотеке).
- `pytest` (указан в `requirements.txt`, нужен только для запуска тестов).

## Создание виртуального окружения и установка зависимостей

```powershell
cd lab_05
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Самому приложению внешние пакеты не нужны.

## Запуск приложения

Из папки `lab_05/`:

```powershell
python -m course_tracker
```

Можно сразу указать свой файл состояния:

```powershell
python -m course_tracker data/custom_state.json
```

При запуске загружается сохраненное состояние (если файл уже есть) и открывается приглашение `course-tracker>`. При выходе командой `exit` состояние автоматически сохраняется.

## Список команд

### Справка и выход
- `help` - список команд и пример использования.
- `exit` - сохранить состояние и выйти.

### Студенты
- `student add <id> "<фио>" <группа>` - добавить студента.
- `student list [id|name|group]` - список студентов с сортировкой.
- `student show <id>` - карточка студента.
- `student deactivate <id>` - перевести студента в неактивные (история сдач сохраняется).
- `student activate <id>` - активировать студента обратно.
- `student search <запрос>` - поиск без учета регистра по id, имени и группе.

### Лабораторные работы
- `lab add <id> "<название>" <макс_балл> <YYYY-MM-DD> <теги_через_запятую> ["<описание>"]` - добавить работу.
- `lab list` - список всех работ.
- `lab show <id>` - подробности по работе.
- `lab search <запрос>` - поиск по названию, описанию и тегам.

### Попытки сдачи
- `submit <student_id> <lab_id> <балл> ["<комментарий>"]` - добавить новую попытку (номер попытки и время ставятся автоматически).
- `submission accept <student_id> <lab_id> <номер>` - принять попытку.
- `submission reject <student_id> <lab_id> <номер> ["<причина>"]` - отклонить попытку.
- `history <student_id>` - история попыток студента.

### Отчеты и рейтинг
- `report student <id>` - прогресс, лучший и средний баллы, список несданных работ.
- `report group` - общая сводка по группе, распределение по диапазонам и лидеры.
- `report lab <id>` - статистика по одной работе.
- `report missing` - кто какие работы еще не сдал.
- `top [N]` - рейтинг лучших студентов (по умолчанию `N = 5`, при равенстве выводит всех лидеров).

### Импорт, экспорт и сохранение
- `import students <путь.csv>` - загрузка студентов из CSV (битые строки пропускаются и выводятся в отчете импорта).
- `import submissions <путь.csv>` - загрузка попыток из CSV.
- `export json <путь.json>` - выгрузка отчета в JSON.
- `export csv <путь.csv>` - выгрузка сводной таблицы студентов в CSV.
- `save` - сразу сохранить состояние в JSON.

### Снимки и отмена
- `snapshot create` - сделать независимый снимок состояния в памяти.
- `snapshot restore` - откатиться к сохраненному снимку.
- `undo` - отменить последнее изменение.

### Память
- `memory` - число объектов, `sys.getsizeof()` коллекций, текущая и пиковая память (`tracemalloc`).
- `memory profile` - сравнение памяти при формировании 20 000 строк отчета списком и генератором.

## Запуск тестов

Из папки `lab_05/`:

```powershell
pytest
```

Тесты лежат в `tests/test_models.py` и `tests/test_services.py`. Они проверяют модели, инварианты, расчеты, итераторы и откат транзакций напрямую, без CLI и без реальных файлов на диске.

## Форматы JSON и CSV

### Файл состояния (`data/state.json`)
```json
{
  "title": "Основы программирования",
  "students": [
    {
      "student_id": "s001",
      "full_name": "Анна Смирнова",
      "group": "P3120",
      "registered_at": "2026-12-16T14:30:00",
      "is_active": true
    }
  ],
  "labs": [
    {
      "laboratory_id": "lab_01",
      "title": "Базовые типы",
      "description": "",
      "max_score": 100.0,
      "deadline": "2026-10-15",
      "tags": ["python", "types"]
    }
  ],
  "submissions": [
    {
      "student_id": "s001",
      "laboratory_id": "lab_01",
      "attempt": 1,
      "score": 87.5,
      "submitted_at": "2026-12-16T14:31:00",
      "comment": "Первая попытка",
      "status": "accepted"
    }
  ]
}
```

### Импорт `students.csv`
Обязательные колонки: `student_id,full_name,group` (дополнительно `is_active`).

### Импорт `submissions.csv`
Обязательные колонки: `student_id,laboratory_id,score` (дополнительно `comment,status`).

### Экспорт `report.csv`
Колонки: `student_id,full_name,group,active,attempts,completed,total_labs,best_average,mean_score`.

## Архитектура проекта

```text
lab_05/
├── course_tracker/
│   ├── __main__.py      # Точка входа python -m course_tracker
│   ├── cli.py           # Консольный цикл, разбор аргументов, вызов сервиса
│   ├── services.py      # Основная логика, отчеты, undo/snapshot, транзакции, замеры памяти
│   ├── models.py        # Student, LaboratoryWork, Submission, Course
│   ├── iterators.py     # SubmissionHistoryView / Iterator и ленивые генераторы
│   ├── storage.py       # Атомарная запись через os.replace, JSON и CSV
│   ├── decorators.py    # Логирование и декоратор @log_operation
│   └── exceptions.py    # Исключения CourseTrackerError
├── data/
│   ├── students.csv
│   └── submissions.csv
├── tests/
│   ├── test_models.py
│   └── test_services.py
├── README.md
├── REPORT.md
└── requirements.txt
```

## Известные ограничения

- Стек `undo` и ручной `snapshot` живут только в памяти во время работы программы и не пишутся в `state.json`.
- Приложение рассчитано на локальную работу одного пользователя с одним файлом состояния.
- При импорте `submissions.csv` номер попытки подбирается автоматически по уже имеющимся записям в курсе.
