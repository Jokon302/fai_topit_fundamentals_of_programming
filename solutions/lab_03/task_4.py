def arithmetic_mean(values: list[float]) -> float:
    """Возвращает среднее арифметическое непустого списка."""
    if not values:
        return 0.0
    total = 0.0
    for v in values:
        total += v
    return total / len(values)


def normalize_name(name: str) -> str:
    """Удаляет лишние пробелы и приводит каждую часть имени к нужному регистру."""
    if not name or not name.strip():
        return ""
    return " ".join(part.capitalize() for part in name.split())


def build_report(
    student: str,
    results: list[int],
    *,
    precision: int = 2,
    prefix: str = "Результат",
) -> str:
    """Формирует строковый отчет о результатах студента."""
    if not results:
        return f"{prefix}: {student} - нет данных"
    avg = arithmetic_mean([float(x) for x in results])
    return f"{prefix}: {student} - среднее {avg:.{precision}f} (работ: {len(results)})"


def collect_tags(*tags: str, lowercase: bool = True) -> tuple[str, ...]:
    """Возвращает очищенные теги без пустых значений и повторов."""
    if not tags:
        return ()
    result = []
    for tag in tags:
        cleaned = tag.strip()
        if lowercase:
            cleaned = cleaned.lower()
        if cleaned and cleaned not in result:
            result.append(cleaned)
    return tuple(result)


assert arithmetic_mean([2.0, 4.0, 6.0]) == 4.0
assert arithmetic_mean([5.0]) == 5.0
assert arithmetic_mean([]) == 0.0

assert normalize_name("  анна   смирнова ") == "Анна Смирнова"
assert normalize_name("boris") == "Boris"
assert normalize_name("   ") == ""

assert build_report("Анна", [80, 90]) == "Результат: Анна - среднее 85.00 (работ: 2)"
assert build_report("Борис", [], prefix="Итог") == "Итог: Борис - нет данных"
assert build_report("Дарья", [95, 90], precision=1) == "Результат: Дарья - среднее 92.5 (работ: 2)"

assert collect_tags("Python", "python", "  ", "Git ") == ("python", "git")
assert collect_tags("A", "B", "A", lowercase=False) == ("A", "B")
assert collect_tags() == ()

print("Проверки assert пройдены")

print(arithmetic_mean([70.0, 85.0, 90.0]))
print(normalize_name("  иван  петров "))
print(build_report("Дарья", [95, 88], precision=1, prefix="Итог"))
print(collect_tags("Python", "GIT", "  ", "git", lowercase=True))

raw_tags = ["  python ", "OOP", "oop", "labs"]
print("Распаковка *:", collect_tags(*raw_tags, lowercase=True))

report_args = ["Илья", [55, 70]]
report_kwargs = {"precision": 3, "prefix": "Контроль"}
print("Распаковка * и **:", build_report(*report_args, **report_kwargs))

course = "Основы программирования"


def outer():
    module = "Модуль 1"

    def inner():
        nonlocal module
        module = "Модуль 1 (обновлён)"
        print(f"inner: course='{course}', module='{module}'")

    inner()
    print(f"outer: module='{module}'")


print()
outer()
print(f"global: course='{course}'")


def add_result_broken(value, results=[]):
    results.append(value)
    return results


def add_result(value, results=None):
    if results is None:
        results = []
    results.append(value)
    return results


print("\nСломанная add_result:")
print(add_result_broken(1))
print(add_result_broken(2))
print(add_result_broken(3))

print("Исправленная add_result:")
print(add_result(1))
print(add_result(2))
print(add_result(3))


def apply_to_results(operation, values):
    return [operation(v) for v in values]


def add_bonus(x):
    return x + 5


scores = [55, 75, 90]
print("\napply_to_results (именованная):", apply_to_results(add_bonus, scores))
print("apply_to_results (lambda):", apply_to_results(lambda x: x * 2, scores))


def make_threshold_checker(threshold):
    def check(score):
        return score >= threshold

    return check


passed_60 = make_threshold_checker(60)
passed_80 = make_threshold_checker(80)

print("Порог 60:", [passed_60(s) for s in scores])
print("Порог 80:", [passed_80(s) for s in scores])
