submissions = [
    ("anna", "lab_01", 5),
    ("boris", "lab_01", 4),
    ("anna", "lab_02", 5),
    ("daria", "lab_01", 3),
    ("boris", "lab_02", 5),
    ("anna", "lab_01", 4),
]

students = set()
labs = set()
attempts_by_student = {}
best_scores = {}
attempt_counts = {}
students_by_lab = {}

for name, lab, score in submissions:
    students.add(name)
    labs.add(lab)

    if name not in attempts_by_student:
        attempts_by_student[name] = []
    attempts_by_student[name].append((lab, score))

    key = (name, lab)
    if key not in best_scores or score > best_scores[key]:
        best_scores[key] = score

    attempt_counts[key] = attempt_counts.get(key, 0) + 1

    if lab not in students_by_lab:
        students_by_lab[lab] = set()
    students_by_lab[lab].add(name)

print("Студенты:", students)
print("Работы:", labs)
print("Попытки студентов:", attempts_by_student)
print("Лучшие баллы:", best_scores)
print("Количество попыток:", attempt_counts)

both = students_by_lab["lab_01"] & students_by_lab["lab_02"]
print("Сдали обе работы:", both)

new_name, new_lab, new_score = "elena", "lab_01", 5
students.add(new_name)
labs.add(new_lab)
if new_name not in attempts_by_student:
    attempts_by_student[new_name] = []
attempts_by_student[new_name].append((new_lab, new_score))

new_key = (new_name, new_lab)
if new_key not in best_scores or new_score > best_scores[new_key]:
    best_scores[new_key] = new_score
attempt_counts[new_key] = attempt_counts.get(new_key, 0) + 1

if new_lab not in students_by_lab:
    students_by_lab[new_lab] = set()
students_by_lab[new_lab].add(new_name)

print("\nПосле добавления (elena, lab_01, 5):")
print("Студенты:", students)
print("Попытки elena:", attempts_by_student["elena"])
print("Лучшие баллы:", best_scores)

queries = [
    "student anna",
    "best anna lab_01",
    "attempts boris lab_02",
    "completed lab_01",
    "student nobody",
    "best anna lab_99",
    "attempts elena lab_02",
    "completed lab_99",
    "help",
    "student",
]

print("\nЗапросы:")
for query in queries:
    parts = query.split()
    if not parts:
        continue

    cmd = parts[0]
    if cmd == "student" and len(parts) == 2:
        res = attempts_by_student.get(parts[1])
        print(f"{query} -> {res if res is not None else 'студент не найден'}")
    elif cmd == "best" and len(parts) == 3:
        res = best_scores.get((parts[1], parts[2]))
        print(f"{query} -> {res if res is not None else 'нет данных'}")
    elif cmd == "attempts" and len(parts) == 3:
        res = attempt_counts.get((parts[1], parts[2]))
        print(f"{query} -> {res if res is not None else 'нет данных'}")
    elif cmd == "completed" and len(parts) == 2:
        res = students_by_lab.get(parts[1])
        print(f"{query} -> {res if res is not None else 'нет данных'}")
    else:
        print(f"{query} -> неизвестная команда")
