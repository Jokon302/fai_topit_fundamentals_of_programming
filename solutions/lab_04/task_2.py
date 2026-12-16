class StepRangeIterator:
    """Итератор для последовательного обхода StepRange."""

    def __init__(self, start: int, stop: int, step: int) -> None:
        self._current = start
        self._stop = stop
        self._step = step

    def __iter__(self) -> "StepRangeIterator":
        return self

    def __next__(self) -> int:
        if self._step > 0 and self._current >= self._stop:
            raise StopIteration
        if self._step < 0 and self._current <= self._stop:
            raise StopIteration

        value = self._current
        self._current += self._step
        return value

    def __repr__(self) -> str:
        return f"StepRangeIterator(current={self._current}, stop={self._stop}, step={self._step})"


class StepRange:
    """Последовательность целых чисел с заданным шагом без хранения списка элементов."""

    def __init__(self, start: int, stop: int, step: int = 1) -> None:
        if step == 0:
            raise ValueError("Шаг не может быть равен 0")
        self._start = start
        self._stop = stop
        self._step = step

    @property
    def start(self) -> int:
        return self._start

    @property
    def stop(self) -> int:
        return self._stop

    @property
    def step(self) -> int:
        return self._step

    def __iter__(self) -> StepRangeIterator:
        """Создает новый независимый итератор для обхода диапазона."""
        return StepRangeIterator(self._start, self._stop, self._step)

    def __len__(self) -> int:
        """Считает количество элементов по формуле без перебора."""
        if self._step > 0:
            if self._start >= self._stop:
                return 0
            return (self._stop - self._start - 1) // self._step + 1

        if self._start <= self._stop:
            return 0
        return (self._start - self._stop - 1) // (-self._step) + 1

    def __contains__(self, value: object) -> bool:
        """Проверяет вхождение числа в диапазон через границы и остаток."""
        if not isinstance(value, int):
            return False
        if self._step > 0:
            return self._start <= value < self._stop and (value - self._start) % self._step == 0
        return self._stop < value <= self._start and (self._start - value) % (-self._step) == 0

    def __repr__(self) -> str:
        return f"StepRange({self._start}, {self._stop}, {self._step})"


def sequential_search(step_range: StepRange, target: int) -> tuple[bool, int]:
    """Ищет элемент обычным перебором и возвращает (найдено, число шагов)."""
    steps = 0
    for item in step_range:
        steps += 1
        if item == target:
            return True, steps
    return False, steps


if __name__ == "__main__":
    numbers = StepRange(2, 11, 3)
    print("Пример:", repr(numbers), "->", list(numbers))

    print("\nГраничные случаи:")
    cases = [
        StepRange(0, 5, 1),
        StepRange(5, 0, -1),
        StepRange(0, 0, 1),
        StepRange(0, 5, -1),
        StepRange(5, 0, -2),
    ]
    for sr in cases:
        print(f"{sr!r:<20} -> {list(sr)}, len={len(sr)}")

    print("\nПовторный обход StepRange(2, 11, 3):")
    print("1-й раз:", list(numbers))
    print("2-й раз:", list(numbers))

    try:
        StepRange(0, 5, 0)
    except ValueError as err:
        print("\nОшибка при step=0:", err)

    demo = StepRange(10, 25, 4)
    it1 = iter(demo)
    it2 = iter(demo)
    print(f"\nДва независимых итератора для {demo!r}:")
    print(f"Старт:        it1={it1._current}, it2={it2._current}")
    print(f"next(it1)={next(it1)} -> it1={it1._current}, it2={it2._current}")
    print(f"next(it1)={next(it1)} -> it1={it1._current}, it2={it2._current}")
    print(f"next(it2)={next(it2)} -> it1={it1._current}, it2={it2._current}")
    print(f"next(it1)={next(it1)} -> it1={it1._current}, it2={it2._current}")
    print(f"next(it2)={next(it2)} -> it1={it1._current}, it2={it2._current}")
    print(f"next(it1)={next(it1)} -> it1={it1._current}, it2={it2._current}")
    print("Остаток it1:", list(it1), "| Остаток it2:", list(it2))

    big_range = StepRange(0, 1_000_000, 3)
    print("\nПроверка принадлежности (999_999 in big_range):", 999_999 in big_range)
    print("Проверка принадлежности (999_998 in big_range):", 999_998 in big_range)
    print("Проверка типа ('10' in big_range):", "10" in big_range)

    print("\nСравнение __contains__ и перебора на StepRange(0, 1_000_000, 3):")
    print(f"{'Число':<10} | {'Есть?':<6} | {'__contains__':<14} | {'Перебор':<10}")
    print("-" * 48)
    for target in [0, 300_000, 999_999, 999_998]:
        fast_found = target in big_range
        seq_found, steps = sequential_search(big_range, target)
        print(f"{target:<10} | {str(fast_found):<6} | {'1 проверка':<14} | {steps:<10}")
