from __future__ import annotations


class StepRangeIterator:
    """Итератор для последовательного обхода диапазона StepRange."""

    def __init__(self, start: int, stop: int, step: int) -> None:
        self._current = start
        self._stop = stop
        self._step = step

    @property
    def current(self) -> int:
        """Текущее значение, которое будет возвращено при следующем шаге."""
        return self._current

    def __iter__(self) -> StepRangeIterator:
        """Итератор возвращает сам себя согласно протоколу итерации."""
        return self

    def __next__(self) -> int:
        """Возвращает очередной элемент диапазона или возбуждает StopIteration."""
        if self._step > 0 and self._current >= self._stop:
            raise StopIteration
        if self._step < 0 and self._current <= self._stop:
            raise StopIteration

        value = self._current
        self._current += self._step
        return value

    def __repr__(self) -> str:
        return (
            f"StepRangeIterator(current={self._current}, "
            f"stop={self._stop}, step={self._step})"
        )


class StepRange:
    """Ленивая последовательность целых чисел от start до stop с шагом step."""

    def __init__(self, start: int, stop: int, step: int = 1) -> None:
        if step == 0:
            raise ValueError("Шаг step не может быть равен 0")
        self._start = start
        self._stop = stop
        self._step = step

    @property
    def start(self) -> int:
        """Начальное значение диапазона (включительно)."""
        return self._start

    @property
    def stop(self) -> int:
        """Граничное значение диапазона (не включительно)."""
        return self._stop

    @property
    def step(self) -> int:
        """Шаг изменения элементов."""
        return self._step

    def __iter__(self) -> StepRangeIterator:
        """Создает новый независимый итератор для каждого обхода."""
        return StepRangeIterator(self._start, self._stop, self._step)

    def __len__(self) -> int:
        """Вычисляет число элементов за O(1) без перебора."""
        if self._step > 0:
            if self._start >= self._stop:
                return 0
            return (self._stop - self._start - 1) // self._step + 1

        if self._start <= self._stop:
            return 0
        return (self._start - self._stop - 1) // (-self._step) + 1

    def __contains__(self, value: object) -> bool:
        """Проверяет принадлежность числа диапазону за O(1) без обхода."""
        if not isinstance(value, int):
            return False
        if self._step > 0:
            return (
                self._start <= value < self._stop
                and (value - self._start) % self._step == 0
            )
        return (
            self._stop < value <= self._start
            and (self._start - value) % (-self._step) == 0
        )

    def __repr__(self) -> str:
        return f"StepRange({self._start}, {self._stop}, {self._step})"


def sequential_contains_steps(step_range: StepRange, target: int) -> tuple[bool, int]:
    """Ищет target последовательным перебором и возвращает (найдено, число шагов)."""
    steps = 0
    for item in step_range:
        steps += 1
        if item == target:
            return True, steps
    return False, steps


def formula_contains_steps(step_range: StepRange, target: int) -> tuple[bool, int]:
    """Проверяет принадлежность через __contains__ и фиксирует число операций."""
    found = target in step_range
    # Вычисление выполняется за постоянное число проверок (границы и остаток от деления)
    return found, 1


if __name__ == "__main__":
    numbers = StepRange(2, 11, 3)
    print("Пример из задания:", repr(numbers), "->", list(numbers))
    assert list(numbers) == [2, 5, 8]

    # Проверка обязательных граничных случаев
    cases = [
        (StepRange(0, 5, 1), [0, 1, 2, 3, 4]),
        (StepRange(5, 0, -1), [5, 4, 3, 2, 1]),
        (StepRange(0, 0, 1), []),
        (StepRange(0, 5, -1), []),
        (StepRange(5, 0, -2), [5, 3, 1]),
    ]
    print("\nПроверка случаев:")
    for sr, expected in cases:
        actual = list(sr)
        print(f"{sr!r:<22} -> {actual}, len={len(sr)}")
        assert actual == expected
        assert len(sr) == len(expected)

    # Повторный обход одного объекта StepRange
    first_pass = list(numbers)
    second_pass = list(numbers)
    print("\nПовторный обход StepRange(2, 11, 3):")
    print("Первый проход:", first_pass)
    print("Второй проход:", second_pass)
    assert first_pass == second_pass == [2, 5, 8]

    # Отклонение нулевого шага
    try:
        StepRange(0, 5, 0)
    except ValueError as err:
        print("\nНулевой шаг отклонён:", err)

    # Два независимых итератора одного диапазона
    demo_range = StepRange(10, 25, 4)  # 10, 14, 18, 22
    it1 = iter(demo_range)
    it2 = iter(demo_range)
    print(f"\nПоочередный обход двух итераторов {demo_range!r}:")
    print(f"Старт:      it1.current={it1.current}, it2.current={it2.current}")

    val1 = next(it1)
    print(f"next(it1) -> {val1:<2} | it1.current={it1.current}, it2.current={it2.current}")
    val1 = next(it1)
    print(f"next(it1) -> {val1:<2} | it1.current={it1.current}, it2.current={it2.current}")
    val2 = next(it2)
    print(f"next(it2) -> {val2:<2} | it1.current={it1.current}, it2.current={it2.current}")
    val1 = next(it1)
    print(f"next(it1) -> {val1:<2} | it1.current={it1.current}, it2.current={it2.current}")
    val2 = next(it2)
    print(f"next(it2) -> {val2:<2} | it1.current={it1.current}, it2.current={it2.current}")
    val1 = next(it1)
    print(f"next(it1) -> {val1:<2} | it1.current={it1.current}, it2.current={it2.current}")

    assert list(it1) == []
    assert list(it2) == [18, 22]

    # Проверка __contains__ и сравнение числа операций на большом диапазоне
    big_range = StepRange(0, 1_000_000, 3)
    assert 999_999 in big_range
    assert 999_998 not in big_range
    assert -3 not in big_range
    assert 1_000_002 not in big_range
    assert "10" not in big_range

    neg_range = StepRange(10, -5, -3)  # 10, 7, 4, 1, -2
    assert 4 in neg_range
    assert -2 in neg_range
    assert -5 not in neg_range
    assert 5 not in neg_range

    print("\nСравнение проверки принадлежности на StepRange(0, 1_000_000, 3):")
    print(f"{'Искомое':<12} | {'Есть?':<6} | {'__contains__':<14} | {'Перебор':<10}")
    print("-" * 52)
    for target in [0, 300_000, 999_999, 999_998]:
        f_res, f_ops = formula_contains_steps(big_range, target)
        s_res, s_ops = sequential_contains_steps(big_range, target)
        assert f_res == s_res
        print(f"{target:<12} | {str(f_res):<6} | {f_ops:<14} | {s_ops:<10}")

    print("\nПроверки task_2.py пройдены")
