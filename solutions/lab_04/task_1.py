from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import TypeVar

try:
    from task_2 import StepRange
except ImportError:
    from .task_2 import StepRange

T = TypeVar("T")
U = TypeVar("U")


def consume(iterable: Iterable[T]) -> list[T]:
    """Собирает элементы iterable, вручную используя iter() и next()."""
    iterator = iter(iterable)
    collected: list[T] = []
    while True:
        try:
            collected.append(next(iterator))
        except StopIteration:
            break
    return collected


def my_enumerate(iterable: Iterable[T], start: int = 0) -> Iterator[tuple[int, T]]:
    """Упрощенный аналог enumerate(): лениво выдает пары (индекс, элемент)."""
    iterator = iter(iterable)
    index = start
    while True:
        try:
            item = next(iterator)
        except StopIteration:
            return
        yield index, item
        index += 1


def my_zip(first: Iterable[T], second: Iterable[U]) -> Iterator[tuple[T, U]]:
    """Упрощенный аналог zip(): объединяет пары элементов до конца короткого источника."""
    first_iter = iter(first)
    second_iter = iter(second)
    while True:
        try:
            left = next(first_iter)
            right = next(second_iter)
        except StopIteration:
            return
        yield left, right


if __name__ == "__main__":
    print("=== Исследование протокола итерации ===")
    values = [10, 20, 30]
    iterator = iter(values)

    print("iterator is values:", iterator is values)
    print("iter(iterator) is iterator:", iter(iterator) is iterator)
    print(next(iterator))
    print(next(iterator))
    print(next(iterator))

    # Четвертый вызов next() приводит к StopIteration:
    # print(next(iterator))

    print("\n=== Проверка consume() на разных источниках ===")
    res_list = consume([1, 2, 3])
    res_tuple = consume(("a", "b", "c"))
    res_str = consume("Python")
    res_range = consume(range(1, 6))

    partial_iter = iter([100, 200, 300, 400])
    first_item = next(partial_iter)
    res_partial = consume(partial_iter)

    print("Список:", res_list)
    print("Кортеж:", res_tuple)
    print("Строка:", res_str)
    print("range(1, 6):", res_range)
    print(f"Частичный итератор (после {first_item}):", res_partial)

    assert res_list == [1, 2, 3]
    assert res_tuple == ["a", "b", "c"]
    assert res_str == ["P", "y", "t", "h", "o", "n"]
    assert res_range == [1, 2, 3, 4, 5]
    assert res_partial == [200, 300, 400]

    print("\n=== Повторный обход списка и его итератора ===")
    source_list = [1, 2, 3]
    print("Список, проход 1:", consume(source_list))
    print("Список, проход 2:", consume(source_list))

    source_iter = iter(source_list)
    first_consume = consume(source_iter)
    second_consume = consume(source_iter)
    print("Итератор, проход 1:", first_consume)
    print("Итератор, проход 2:", second_consume)
    assert first_consume == [1, 2, 3]
    assert second_consume == []

    print("\n=== Проверка my_enumerate() и my_zip() ===")
    print("my_enumerate списка:", list(my_enumerate(["a", "b", "c"], start=1)))
    print("my_enumerate строки:", list(my_enumerate("abc")))
    print("my_enumerate генератора:", list(my_enumerate((x * 10 for x in range(3)), start=10)))
    print("my_enumerate StepRange:", list(my_enumerate(StepRange(2, 11, 3), start=1)))

    assert list(my_enumerate(["a", "b", "c"], start=1)) == [(1, "a"), (2, "b"), (3, "c")]
    assert list(my_enumerate("abc")) == [(0, "a"), (1, "b"), (2, "c")]
    assert list(my_enumerate((x * 10 for x in range(3)), start=10)) == [(10, 0), (11, 10), (12, 20)]
    assert list(my_enumerate(StepRange(2, 11, 3), start=1)) == [(1, 2), (2, 5), (3, 8)]

    zip_list_str = list(my_zip([1, 2, 3, 4], "ab"))
    zip_gen_step = list(my_zip((x * x for x in range(1, 6)), StepRange(10, 25, 5)))
    zip_empty = list(my_zip([], StepRange(0, 5, 1)))

    print("my_zip (список и строка):", zip_list_str)
    print("my_zip (генератор и StepRange):", zip_gen_step)
    print("my_zip (пустой источник):", zip_empty)

    assert zip_list_str == [(1, "a"), (2, "b")]
    assert zip_gen_step == [(1, 10), (4, 15), (9, 20)]
    assert zip_empty == []

    print("\nПроверки task_1.py пройдены")
