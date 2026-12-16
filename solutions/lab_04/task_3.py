from __future__ import annotations

import gc
import tracemalloc
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from typing import TypeVar

T = TypeVar("T")


def read_measurements(lines: Iterable[str]) -> Iterator[float]:
    """Преобразует непустые строки в вещественные числа."""
    for line in lines:
        stripped = line.strip()
        if stripped:
            yield float(stripped)


def filter_range(
    values: Iterable[float], minimum: float, maximum: float
) -> Iterator[float]:
    """Пропускает только значения из закрытого диапазона [minimum, maximum]."""
    if minimum > maximum:
        raise ValueError("Нижняя граница диапазона не может превышать верхнюю")
    for value in values:
        if minimum <= value <= maximum:
            yield value


def moving_average(values: Iterable[float], window_size: int) -> Iterator[float]:
    """Выдает скользящее среднее для каждого полного окна размера window_size."""
    if isinstance(window_size, bool) or not isinstance(window_size, int) or window_size <= 0:
        raise ValueError("Размер окна window_size должен быть положительным целым числом")

    window: deque[float] = deque()
    window_sum = 0.0
    for value in values:
        if len(window) == window_size:
            window_sum -= window.popleft()
        window.append(value)
        window_sum += value
        if len(window) == window_size:
            yield window_sum / window_size


def take(n: int, iterable: Iterable[T]) -> Iterator[T]:
    """Лениво возвращает не более n первых элементов из iterable."""
    if n < 0:
        raise ValueError("Количество элементов n не может быть отрицательным")
    if n == 0:
        return
    taken = 0
    for item in iterable:
        yield item
        taken += 1
        if taken == n:
            return


def drop(n: int, iterable: Iterable[T]) -> Iterator[T]:
    """Лениво пропускает первые n элементов и выдает остальные."""
    if n < 0:
        raise ValueError("Количество пропускаемых элементов n не может быть отрицательным")
    iterator = iter(iterable)
    for _ in range(n):
        try:
            next(iterator)
        except StopIteration:
            return
    yield from iterator


def batch(iterable: Iterable[T], size: int) -> Iterator[tuple[T, ...]]:
    """Лениво группирует элементы iterable в кортежи размером до size."""
    if size <= 0:
        raise ValueError("Размер пакета size должен быть положительным")
    iterator = iter(iterable)
    while True:
        chunk: list[T] = []
        for _ in range(size):
            try:
                chunk.append(next(iterator))
            except StopIteration:
                break
        if not chunk:
            return
        yield tuple(chunk)


def build_measurement_pipeline(
    lines: Iterable[str],
    minimum: float = 0.0,
    maximum: float = 50.0,
    window_size: int = 2,
) -> Iterator[float]:
    """Собирает ленивый конвейер обработки измерений."""
    parsed = read_measurements(lines)
    filtered = filter_range(parsed, minimum, maximum)
    return moving_average(filtered, window_size)


def run_lazy_benchmark(count: int) -> tuple[int, float]:
    """Обрабатывает count измерений через ленивый конвейер без списков."""
    lines = (f"{10.0 + (i % 40):.1f}" for i in range(count))
    pipeline = build_measurement_pipeline(lines, minimum=5.0, maximum=45.0, window_size=5)
    processed = 0
    total = 0.0
    for avg in pipeline:
        processed += 1
        total += avg
    return processed, total


def run_eager_benchmark(count: int) -> tuple[int, float]:
    """Обрабатывает count измерений с созданием списка на каждом этапе."""
    raw = [f"{10.0 + (i % 40):.1f}" for i in range(count)]
    parsed = [float(line.strip()) for line in raw if line.strip()]
    filtered = [x for x in parsed if 5.0 <= x <= 45.0]
    averages = [
        sum(filtered[i : i + 5]) / 5 for i in range(len(filtered) - 4)
    ]
    return len(averages), sum(averages)


def measure_peak_kb(func: Callable[[], tuple[int, float]]) -> tuple[int, float, float, float]:
    """Измеряет текущую и пиковую память (в КБ) выполнения функции через tracemalloc."""
    gc.collect()
    tracemalloc.start()
    processed, total = func()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return processed, total, current / 1024, peak / 1024


if __name__ == "__main__":
    raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]
    original_snapshot = list(raw_lines)

    print("=== Ленивый конвейер измерений ===")
    pipeline = build_measurement_pipeline(raw_lines, minimum=0.0, maximum=50.0, window_size=2)
    first_val = next(pipeline)
    second_val = next(pipeline)
    remaining_vals = list(pipeline)
    exhausted_vals = list(pipeline)

    print("Первое значение (next):", first_val)
    print("Второе значение (next):", second_val)
    print("Оставшиеся значения (list):", remaining_vals)
    print("Повторный обход исчерпанного генератора:", exhausted_vals)

    new_pipeline = build_measurement_pipeline(raw_lines, minimum=0.0, maximum=50.0, window_size=2)
    full_vals = list(new_pipeline)
    print("Новый конвейер с начала:", full_vals)

    assert first_val == 11.25
    assert second_val == 12.0
    assert remaining_vals == [12.25, 11.25]
    assert exhausted_vals == []
    assert full_vals == [11.25, 12.0, 12.25, 11.25]
    assert raw_lines == original_snapshot

    # Проверка отклонения некорректного размера окна
    try:
        list(moving_average([1.0, 2.0], 0))
    except ValueError as err:
        print("Некорректный размер окна отклонён:", err)

    print("\n=== Включения и генераторное выражение ===")
    even_squares = [x ** 2 for x in range(1, 21) if x % 2 == 0]
    non_empty_lengths = {len(line) for line in raw_lines if line}
    squares_dict = {x: x ** 2 for x in range(1, 11)}
    big_sum = sum(x ** 2 for x in range(1, 100_001))

    print("Квадраты четных чисел (1..20):", even_squares)
    print("Длины непустых строк:", non_empty_lengths)
    print("Словарь квадратов (1..10):", squares_dict)
    print("Сумма квадратов 1..100_000:", big_sum)

    assert len(even_squares) == 10
    assert non_empty_lengths == {3, 4, 5}
    assert squares_dict[7] == 49
    assert big_sum == 100_000 * 100_001 * 200_001 // 6

    print("\n=== Практическое расширение: take, drop, batch ===")
    extended_lines = raw_lines + ["14.5", "11.0", "12.0", "15.0"]
    pipe_for_batches = build_measurement_pipeline(
        extended_lines, minimum=0.0, maximum=50.0, window_size=2
    )
    # Пропускаем 1 значение, берем 6, группируем по 2
    batches = list(batch(take(6, drop(1, pipe_for_batches)), 2))
    print("Пакеты (drop 1 -> take 6 -> batch 2):", batches)
    assert batches == [(12.0, 12.25), (11.25, 12.0), (12.75, 11.5)]

    # Проверка, что take() не тянет лишние элементы из источника
    stream = iter([10, 20, 30, 40])
    assert list(take(2, stream)) == [10, 20]
    assert next(stream) == 30

    print("\n=== Сравнение пиковой памяти (tracemalloc, 100 000 элементов) ===")
    lazy_count, lazy_sum, lazy_cur, lazy_peak = measure_peak_kb(lambda: run_lazy_benchmark(100_000))
    eager_count, eager_sum, eager_cur, eager_peak = measure_peak_kb(lambda: run_eager_benchmark(100_000))

    assert lazy_count == eager_count
    assert abs(lazy_sum - eager_sum) < 1e-6

    print(f"{'Вариант':<20} | {'Элементов':>10} | {'Текущая, KB':>12} | {'Пиковая, KB':>12}")
    print("-" * 64)
    print(f"{'Ленивый конвейер':<20} | {lazy_count:>10} | {lazy_cur:>12.2f} | {lazy_peak:>12.2f}")
    print(f"{'Списки на этапах':<20} | {eager_count:>10} | {eager_cur:>12.2f} | {eager_peak:>12.2f}")
    if lazy_peak > 0:
        print(f"Отношение пиковой памяти (списки / конвейер): {eager_peak / lazy_peak:.1f}x")

    print("\nПроверки task_3.py пройдены")
