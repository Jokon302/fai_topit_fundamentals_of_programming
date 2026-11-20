students = {
    "Анна": [78, 91, 84, 88],
    "Борис": [60, 72, 68],
    "Дарья": [95, 93, 97, 90],
    "Илья": [55, 61],
}


def mean(values: list[float]) -> float:
    """Возвращает среднее арифметическое списка или 0.0 для пустого списка."""
    if not values:
        return 0.0
    total = 0.0
    for v in values:
        total += v
    return total / len(values)


def minimum(values: list[float]) -> float:
    """Возвращает минимальный элемент списка или 0.0 для пустого списка."""
    if not values:
        return 0.0
    best = values[0]
    for v in values[1:]:
        if v < best:
            best = v
    return best


def maximum(values: list[float]) -> float:
    """Возвращает максимальный элемент списка или 0.0 для пустого списка."""
    if not values:
        return 0.0
    best = values[0]
    for v in values[1:]:
        if v > best:
            best = v
    return best


def classify(score: float) -> str:
    """Определяет текстовую категорию по баллу."""
    if score >= 90:
        return "отличный"
    elif score >= 75:
        return "хороший"
    elif score >= 60:
        return "удовлетворительный"
    else:
        return "недостаточный"


def student_summary(name: str, results: list[int]) -> dict:
    """Формирует словарь статистики одного студента."""
    if not results:
        return {
            "name": name,
            "mean": None,
            "min": None,
            "max": None,
            "category": "нет результатов",
            "count": 0,
        }
    float_results = [float(x) for x in results]
    avg = mean(float_results)
    return {
        "name": name,
        "mean": avg,
        "min": minimum(float_results),
        "max": maximum(float_results),
        "category": classify(avg),
        "count": len(results),
    }


def group_summary(students: dict[str, list[int]]) -> dict:
    """Возвращает общую статистику группы (студенты без оценок не учитываются в среднем)."""
    category_counts = {
        "отличный": 0,
        "хороший": 0,
        "удовлетворительный": 0,
        "недостаточный": 0,
    }
    valid_means = []
    no_results_count = 0

    for name, results in students.items():
        summary = student_summary(name, results)
        if summary["count"] == 0:
            no_results_count += 1
        else:
            valid_means.append(summary["mean"])
            cat = summary["category"]
            category_counts[cat] += 1

    return {
        "group_mean": mean(valid_means),
        "category_counts": category_counts,
        "no_results_count": no_results_count,
    }


def find_top_students(students: dict[str, list[int]]) -> list[str]:
    """Возвращает список студентов с максимальным средним баллом."""
    means = {}
    for name, results in students.items():
        if results:
            means[name] = mean([float(x) for x in results])
    if not means:
        return []
    top_score = maximum(list(means.values()))
    return [name for name, avg in means.items() if avg == top_score]


def format_report(student_data: list[dict], group_data: dict) -> str:
    """Собирает текстовый отчёт по группе."""
    lines = ["=" * 48, "ОТЧЁТ ПО ГРУППЕ", "=" * 48]
    if not student_data:
        lines.append("Нет данных о студентах")
    for s in student_data:
        if s["count"] == 0:
            lines.append(f"{s['name']}: нет результатов")
        else:
            lines.append(
                f"{s['name']}: среднее={s['mean']:.2f}, "
                f"мин={s['min']:.0f}, макс={s['max']:.0f}, категория={s['category']}"
            )
    lines.append("-" * 48)
    lines.append(f"Среднее по группе: {group_data['group_mean']:.2f}")
    lines.append("Категории:")
    for cat, count in group_data["category_counts"].items():
        lines.append(f"  {cat}: {count}")
    if group_data["no_results_count"] > 0:
        lines.append(f"  нет результатов: {group_data['no_results_count']}")
    lines.append("=" * 48)
    return "\n".join(lines)


summaries = [student_summary(name, res) for name, res in students.items()]
group = group_summary(students)
tops = find_top_students(students)

print(format_report(summaries, group))
print("Лидер(ы):", ", ".join(tops))

ranking = sorted(
    students.keys(),
    key=lambda n: mean([float(x) for x in students[n]]) if students[n] else -1.0,
    reverse=True,
)
print("\nРейтинг:")
for pos, name in enumerate(ranking, 1):
    if students[name]:
        print(f"{pos}. {name} - {mean([float(x) for x in students[name]]):.2f}")
    else:
        print(f"{pos}. {name} - нет результатов")

print("\nСценарий 2: один студент")
one = {"Мария": [82, 79]}
print(format_report([student_summary(n, r) for n, r in one.items()], group_summary(one)))
print("Лидер:", find_top_students(one))

print("\nСценарий 3: несколько лидеров")
tied = {"Иван": [85, 85], "Ольга": [85, 85], "Павел": [70, 76]}
print(format_report([student_summary(n, r) for n, r in tied.items()], group_summary(tied)))
print("Лидеры:", find_top_students(tied))

print("\nСценарий 4: пустая группа")
empty = {}
print(format_report([], group_summary(empty)))
print("Лидеры:", find_top_students(empty))

print("\nСценарий 5: студент без результатов")
no_res = {"Борис": [60], "Юля": []}
print(format_report([student_summary(n, r) for n, r in no_res.items()], group_summary(no_res)))
print("Лидер:", find_top_students(no_res))

print("\nСценарий 6: граничные значения категорий")
bounds = {"S59": [59], "S60": [60], "S74": [74], "S75": [75], "S89": [89], "S90": [90]}
for s in [student_summary(n, r) for n, r in bounds.items()]:
    print(f"{s['name']}: {s['mean']:.0f} -> {s['category']}")
