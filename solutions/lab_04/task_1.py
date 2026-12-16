from task_2 import StepRange


def consume(iterable) -> list:
    """Собирает элементы iterable, вручную используя iter() и next()."""
    it = iter(iterable)
    result = []
    while True:
        try:
            result.append(next(it))
        except StopIteration:
            break
    return result


def my_enumerate(iterable, start=0):
    it = iter(iterable)
    index = start
    while True:
        try:
            item = next(it)
        except StopIteration:
            break
        yield index, item
        index += 1


def my_zip(first, second):
    it1 = iter(first)
    it2 = iter(second)
    while True:
        try:
            a = next(it1)
            b = next(it2)
        except StopIteration:
            break
        yield a, b


if __name__ == "__main__":
    values = [10, 20, 30]
    iterator = iter(values)

    print("iterator is values:", iterator is values)
    print("iter(iterator) is iterator:", iter(iterator) is iterator)
    print(next(iterator))
    print(next(iterator))
    print(next(iterator))
    # После третьего элемента четвертый вызов вызывает StopIteration:
    # print(next(iterator))

    print("\nПроверка consume():")
    print("Список:", consume([1, 2, 3]))
    print("Кортеж:", consume(("a", "b", "c")))
    print("Строка:", consume("Python"))
    print("range:", consume(range(1, 6)))

    part_iter = iter([100, 200, 300, 400])
    print("Первый элемент вручную:", next(part_iter))
    print("Остаток через consume:", consume(part_iter))

    print("\nПовторный обход списка и итератора:")
    nums = [1, 2, 3]
    print("Список 1-й раз:", consume(nums))
    print("Список 2-й раз:", consume(nums))

    nums_iter = iter(nums)
    print("Итератор 1-й раз:", consume(nums_iter))
    print("Итератор 2-й раз:", consume(nums_iter))

    print("\nАналоги enumerate и zip:")
    print("my_enumerate списка:", list(my_enumerate(["a", "b", "c"], start=1)))
    print("my_enumerate строки:", list(my_enumerate("abc")))
    print("my_enumerate генератора:", list(my_enumerate((x * 10 for x in range(3)), start=10)))
    print("my_enumerate StepRange:", list(my_enumerate(StepRange(2, 11, 3), start=1)))

    print("my_zip список и строка:", list(my_zip([1, 2, 3, 4], "ab")))
    print("my_zip генератор и StepRange:", list(my_zip((x * x for x in range(1, 6)), StepRange(10, 25, 5))))
    print("my_zip с пустым источником:", list(my_zip([], StepRange(0, 5, 1))))
