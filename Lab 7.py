"""Лабораторная работа № 7. Вариант 4: Библиотечные выдачи."""

from __future__ import annotations

import unittest
from functools import reduce
from typing import Callable


def validate_loan(loan: tuple[str, int, float]) -> tuple[str, int, float]:
    """Проверяет корректность записи выдачи: (reader_id, overdue_days, daily_fine)."""
    if not isinstance(loan, tuple) or len(loan) != 3:
        raise TypeError("Запись выдачи должна быть кортежем из 3 элементов")
    reader_id, overdue_days, daily_fine = loan
    if not isinstance(reader_id, str) or not reader_id.strip():
        raise ValueError("Идентификатор читателя должен быть непустой строкой")
    if isinstance(overdue_days, bool) or not isinstance(overdue_days, int) or overdue_days < 0:
        raise ValueError("Число дней просрочки должно быть целым числом >= 0")
    if (
        isinstance(daily_fine, bool)
        or not isinstance(daily_fine, (int, float))
        or float(daily_fine) < 0
    ):
        raise ValueError("Суточный штраф должен быть числом >= 0")
    return (reader_id.strip(), overdue_days, float(daily_fine))


def validate_loans(loans: list[tuple[str, int, float]]) -> list[tuple[str, int, float]]:
    """Возвращает новый список проверенных записей выдачи без изменения входа."""
    return [validate_loan(item) for item in loans]


def filter_overdue_loans(
    loans: list[tuple[str, int, float]],
    min_days: int = 1,
) -> list[tuple[str, int, float]]:
    """Возвращает новый список просроченных выдач с просрочкой не меньше min_days."""
    checked = validate_loans(loans)
    return list(filter(lambda item: item[1] >= min_days, checked))


def calc_loan_fine(loan: tuple[str, int, float]) -> float:
    """Вычисляет штраф за одну запись выдачи."""
    _, overdue_days, daily_fine = validate_loan(loan)
    return overdue_days * daily_fine


def transform_fines(
    loans: list[tuple[str, int, float]],
    operation: Callable[[float], float],
) -> list[float]:
    """Применяет функцию высшего порядка к штрафам каждой выдачи."""
    checked = validate_loans(loans)
    base_fines = list(map(calc_loan_fine, checked))
    return [operation(fine) for fine in base_fines]


def add_loan_immutable(
    loans: list[tuple[str, int, float]],
    new_loan: tuple[str, int, float],
) -> list[tuple[str, int, float]]:
    """Неизменяемое преобразование: возвращает новый список с добавленной записью."""
    checked = validate_loans(loans)
    validated_new = validate_loan(new_loan)
    return [*checked, validated_new]


def recursive_fine_sum(
    loans: list[tuple[str, int, float]],
    index: int = 0,
) -> float:
    """Рекурсивно вычисляет сумму штрафов по индексу без создания срезов."""
    if index < 0:
        raise ValueError("Индекс не может быть отрицательным")
    if index >= len(loans):
        return 0.0
    current_fine = calc_loan_fine(loans[index])
    return current_fine + recursive_fine_sum(loans, index + 1)


def summarize_loans(loans: list[tuple[str, int, float]]) -> dict[str, object]:
    """Формирует неизменяемый сводный отчёт по выдачам и штрафам."""
    checked = validate_loans(loans)
    overdue = filter_overdue_loans(checked, min_days=1)
    fines = [calc_loan_fine(item) for item in overdue]
    total_fine = reduce(lambda acc, val: acc + val, fines, 0.0)
    rec_total = recursive_fine_sum(checked, 0)
    return {
        "total_loans": len(checked),
        "overdue_count": len(overdue),
        "overdue_records": tuple(overdue),
        "total_fine": round(total_fine, 2),
        "recursive_total_fine": round(rec_total, 2),
    }


class LibraryLoansTests(unittest.TestCase):
    """Автоматические тесты для варианта 4 (не менее 8 сценариев)."""

    def test_input_list_not_mutated_on_add_and_filter(self) -> None:
        source = [("R01", 3, 15.0), ("R02", 0, 10.0)]
        snapshot = list(source)
        updated = add_loan_immutable(source, ("R03", 2, 20.0))
        overdue = filter_overdue_loans(source)
        self.assertEqual(source, snapshot)
        self.assertEqual(len(updated), 3)
        self.assertEqual(overdue, [("R01", 3, 15.0)])

    def test_recursive_fine_sum_matches_summary(self) -> None:
        loans = [("R01", 4, 12.5), ("R02", 0, 12.5), ("R03", 2, 10.0)]
        summary = summarize_loans(loans)
        self.assertAlmostEqual(recursive_fine_sum(loans), 70.0)
        self.assertEqual(summary["total_fine"], summary["recursive_total_fine"])

    def test_empty_loans_returns_zero_fine(self) -> None:
        self.assertEqual(recursive_fine_sum([]), 0.0)
        self.assertEqual(filter_overdue_loans([]), [])
        summary = summarize_loans([])
        self.assertEqual(summary["total_loans"], 0)
        self.assertEqual(summary["overdue_count"], 0)
        self.assertEqual(summary["total_fine"], 0.0)

    def test_transform_fines_higher_order(self) -> None:
        loans = [("R01", 2, 50.0), ("R02", 1, 20.0)]
        discounted = transform_fines(loans, lambda x: x * 0.5)
        self.assertEqual(discounted, [50.0, 10.0])

    def test_pure_deterministic_repeated_calls(self) -> None:
        loans = [("R01", 5, 10.0), ("R02", 3, 8.0)]
        first = summarize_loans(loans)
        second = summarize_loans(loans)
        self.assertEqual(first, second)

    def test_boundary_zero_overdue_days_not_overdue(self) -> None:
        loans = [("R01", 0, 25.0)]
        self.assertEqual(filter_overdue_loans(loans), [])
        self.assertEqual(recursive_fine_sum(loans), 0.0)

    def test_invalid_negative_overdue_days_raises(self) -> None:
        with self.assertRaises(ValueError):
            validate_loan(("R01", -1, 10.0))

    def test_invalid_bool_as_days_raises_type_error(self) -> None:
        with self.assertRaises(TypeError):
            validate_loan(("R01", True, 10.0))


def main() -> None:
    """Императивная оболочка: подготовка данных, вызов ядра и вывод."""
    sample_loans = [
        ("R001", 4, 15.0),
        ("R002", 0, 15.0),
        ("R003", 7, 10.0),
        ("R004", 2, 20.0),
    ]
    report = summarize_loans(sample_loans)
    discounted_fines = transform_fines(sample_loans, lambda x: round(x * 0.8, 2))
    print("Отчёт по выдачам:", report)
    print("Штрафы со скидкой 20%:", discounted_fines)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LibraryLoansTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)


if __name__ == "__main__":
    main()