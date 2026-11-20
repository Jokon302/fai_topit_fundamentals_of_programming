measurements = [12, 15, 11, 18, 18, 9, 21, 15, 7, 18]

total = 0
minimum = measurements[0]
maximum = measurements[0]
even_count = 0

for x in measurements:
    total += x
    if x < minimum:
        minimum = x
    if x > maximum:
        maximum = x
    if x % 2 == 0:
        even_count += 1

mean = total / len(measurements)

above_mean = 0
for x in measurements:
    if x > mean:
        above_mean += 1

print("Сумма:", total)
print("Минимум:", minimum)
print("Максимум:", maximum)
print(f"Среднее: {mean:.2f}")
print("Чётных значений:", even_count)
print("Больше среднего:", above_mean)

target = int(input("\nВведите число для поиска: "))
found_index = -1
for i in range(len(measurements)):
    if measurements[i] == target:
        found_index = i
        break
print("Индекс первого вхождения:", found_index)


def is_prime(n):
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True


print("\nПроверка простоты:")
for num in [1, 2, 3, 4, 9, 17, 25, 29, 97]:
    print(f"{num}: {is_prime(num)}")


def selection_sort(values):
    arr = values[:]
    for i in range(len(arr)):
        min_idx = i
        for j in range(i + 1, len(arr)):
            if arr[j] < arr[min_idx]:
                min_idx = j
        arr[i], arr[min_idx] = arr[min_idx], arr[i]
    return arr


def linear_search(values, item):
    comparisons = 0
    for i in range(len(values)):
        comparisons += 1
        if values[i] == item:
            return i, comparisons
    return -1, comparisons


def binary_search(values, item):
    left = 0
    right = len(values) - 1
    comparisons = 0
    while left <= right:
        mid = (left + right) // 2
        comparisons += 1
        if values[mid] == item:
            return mid, comparisons
        elif values[mid] < item:
            left = mid + 1
        else:
            right = mid - 1
    return -1, comparisons


print("\nСравнение поиска:")
print(f"{'Размер':<8} | {'Линейный':<10} | {'Бинарный':<10}")
print("-" * 34)
for size in [10, 100, 1000]:
    unsorted_data = list(range(size - 1, -1, -1))
    sorted_data = selection_sort(unsorted_data)
    search_item = size - 1
    _, lin_cmp = linear_search(sorted_data, search_item)
    _, bin_cmp = binary_search(sorted_data, search_item)
    print(f"{size:<8} | {lin_cmp:<10} | {bin_cmp:<10}")
