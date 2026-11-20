score = int(input("Введите результат студента (0-100): "))
work_type = input("Введите тип работы (exam / project / practice): ")
absences = int(input("Введите количество пропусков (0-5): "))

if score < 0 or score > 100:
    print("Ошибка: результат должен быть в диапазоне от 0 до 100")
elif absences < 0 or absences > 5:
    print("Ошибка: количество пропусков должно быть в диапазоне от 0 до 5")
else:
    if score >= 90:
        level = "отличный"
    elif score >= 75:
        level = "хороший"
    elif score >= 60:
        level = "удовлетворительный"
    else:
        level = "недостаточный"

    if absences > 3:
        if level == "отличный":
            level = "хороший"
        elif level == "хороший":
            level = "удовлетворительный"
        elif level == "удовлетворительный":
            level = "недостаточный"

    match work_type:
        case "exam":
            work_label = "экзаменационная работа"
        case "project":
            work_label = "проектная работа"
        case "practice":
            work_label = "практическая работа"
        case _:
            work_label = "неизвестный тип работы"

    print(f"Результат: {score}, тип: {work_label}, уровень: {level}, пропуски: {absences}")

records = [
    (100, "exam", 0),
    (90, "project", 0),
    (90, "exam", 4),
    (89, "practice", 1),
    (75, "exam", 3),
    (74, "project", 0),
    (60, "practice", 0),
    (60, "exam", 5),
    (59, "practice", 2),
    (0, "project", 5),
]

results = []
counts = {
    "отличный": 0,
    "хороший": 0,
    "удовлетворительный": 0,
    "недостаточный": 0,
}

for rec_score, rec_type, rec_absences in records:
    if rec_score < 0 or rec_score > 100 or rec_absences < 0 or rec_absences > 5:
        results.append(f"ошибка данных: ({rec_score}, {rec_type}, {rec_absences})")
        continue

    if rec_score >= 90:
        rec_level = "отличный"
    elif rec_score >= 75:
        rec_level = "хороший"
    elif rec_score >= 60:
        rec_level = "удовлетворительный"
    else:
        rec_level = "недостаточный"

    if rec_absences > 3:
        if rec_level == "отличный":
            rec_level = "хороший"
        elif rec_level == "хороший":
            rec_level = "удовлетворительный"
        elif rec_level == "удовлетворительный":
            rec_level = "недостаточный"

    match rec_type:
        case "exam":
            rec_type_label = "экзаменационная работа"
        case "project":
            rec_type_label = "проектная работа"
        case "practice":
            rec_type_label = "практическая работа"
        case _:
            rec_type_label = "неизвестный тип работы"

    results.append(
        f"балл={rec_score}, {rec_type_label}, пропуски={rec_absences} -> {rec_level}"
    )
    counts[rec_level] += 1

print("\nРезультаты по списку:")
for line in results:
    print(line)

print("\nСводка по уровням:")
for level_name, count in counts.items():
    print(f"{level_name}: {count}")
