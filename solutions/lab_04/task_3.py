import tracemalloc
from collections import deque
from collections.abc import Iterable, Iterator


def read_measurements(lines: Iterable[str]) -> Iterator[float]:
    """Преобразует непустые строки в вещественные числа."""
    for line in lines:
        text = line.strip()
        if text:
            yield float(text)


def filter_range(values: Iterable[float], minimum: float, maximum: float) -> Iterator[float]:
    """Пропускает только значения из закрытого диапазона [minimum, maximum]."""
    if minimum > maximum:
        raise ValueError("Нижняя граница диапазона больше верхней")
    for val in values:
        if minimum <= val <= maximum:
            yield val


def moving_average(values: Iterable[float], window_size: int) -> Iterator[float]:
    """Выдает скользящее среднее для заданного размера окна."""
    if window_size <= 0:
        raise ValueError("Размер окна должен быть больше 0")

    window: deque[float] = deque(maxlen=window_size)
    for val in values:
        window.append(val)
        if len(window) == window_size:
            yield sum(window) / window_size


def take(n: int, iterable: Iterable) -> Iterator:
    """Возвращает не более n первых элементов из iterable."""
    if n < 0:
        raise ValueError("n не может быть отрицательным")
    if n == 0:
        return
    count = 0
    for item in iterable:
        yield item
        count += 1
        if count >= n:
            break


def drop(n: int, iterable: Iterable) -> Iterator:
    """Пропускает первые n элементов и выдает остальные."""
    if n < 0:
        raise ValueError("n не может быть отрицательным")
    it = iter(iterable)
    for _ in range(n):
        try:
            next(it)
        except StopIteration:
            return
    yield from it


def batch(iterable: Iterable, size: int) -> Iterator[tuple]:
    """Группирует элементы в кортежи размером до size."""
    if size <= 0:
        raise ValueError("Размер пакета должен быть больше 0")
    it = iter(iterable)
    while True:
        chunk = []
        for _ in range(size):
            try:
                chunk.append(next(it))
            except StopIteration:
                break
        if not chunk:
            break
        yield tuple(chunk)


if __name__ == "__main__":
    raw_lines = ["10.0", "", "12.5", "100.0", "11.5", "13.0", "9.5"]

    pipeline = moving_average(
        filter_range(read_measurements(raw_lines), 0.0, 50.0),
        window_size=2,
    )
    print("Первое значение:", next(pipeline))
    print("Второе значение:", next(pipeline))
    print("Остаток в списке:", list(pipeline))
    print("Повторный обход исчерпанного:", list(pipeline))

    new_pipeline = moving_average(
        filter_range(read_measurements(raw_lines), 0.0, 50.0),
        window_size=2,
    )
    print("Новый конвейер с начала:", list(new_pipeline))
    print("Исходный список не изменился:", raw_lines)

    try:
        list(moving_average([1.0, 2.0], 0))
    except ValueError as err:
        print("Некорректное окно:", err)

    print("\nВключения и генераторное выражение:")
    even_squares = [x ** 2 for x in range(1, 21) if x % 2 == 0]
    non_empty_lengths = {len(s) for s in raw_lines if s}
    squares_dict = {x: x ** 2 for x in range(1, 11)}
    big_sum = sum(x ** 2 for x in range(1, 100_001))

    print("Квадраты четных (1..20):", even_squares)
    print("Длины непустых строк:", non_empty_lengths)
    print("Словарь квадратов (1..10):", squares_dict)
    print("Сумма квадратов 1..100_000:", big_sum)

    print("\nПакетная обработка (take, drop, batch):")
    more_lines = raw_lines + ["14.5", "11.0", "12.0", "15.0"]
    pipe2 = moving_average(
        filter_range(read_measurements(more_lines), 0.0, 50.0),
        window_size=2,
    )
    batches = list(batch(take(6, drop(1, pipe2)), 2))
    print("drop(1) -> take(6) -> batch(2):", batches)

    stream = iter([10, 20, 30, 40])
    print("take(2) из потока:", list(take(2, stream)), "| следующий в потоке:", next(stream))

    print("\nСравнение памяти (tracemalloc, 100 000 элементов):")
    count = 100_000

    tracemalloc.start()
    lazy_lines = (f"{10.0 + (i % 40):.1f}" for i in range(count))
    lazy_pipe = moving_average(filter_range(read_measurements(lazy_lines), 5.0, 45.0), 5)
    lazy_count = 0
    lazy_sum = 0.0
    for val in lazy_pipe:
        lazy_count += 1
        lazy_sum += val
    lazy_cur, lazy_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    tracemalloc.start()
    raw = [f"{10.0 + (i % 40):.1f}" for i in range(count)]
    parsed = [float(s.strip()) for s in raw if s.strip()]
    filtered = [x for x in parsed if 5.0 <= x <= 45.0]
    averages = [sum(filtered[i : i + 5]) / 5 for i in range(len(filtered) - 4)]
    eager_count = len(averages)
    eager_sum = sum(averages)
    eager_cur, eager_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f"Ленивый конвейер: элементов={lazy_count}, сумма={lazy_sum:.1f}, текущая={lazy_cur / 1024:.2f} KB, пик={lazy_peak / 1024:.2f} KB")
    print(f"Списки на этапах: элементов={eager_count}, сумма={eager_sum:.1f}, текущая={eager_cur / 1024:.2f} KB, пик={eager_peak / 1024:.2f} KB")
    if lazy_peak > 0:
        print(f"Разница по пиковой памяти: в {eager_peak / lazy_peak:.1f} раз")
