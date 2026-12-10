"""Лабораторная работа 13. Вариант 4: Библиотека."""

from __future__ import annotations

import sys
import unittest
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from random import Random
from statistics import median
from threading import Lock
from time import perf_counter, sleep
from typing import Callable


@dataclass(frozen=True)
class LoanRecord:
    """Запись об учебной выдаче книги."""

    reader_id: str
    book_id: str
    days_overdue: int
    returned: bool


def validate_record(record: LoanRecord) -> None:
    """Проверяет корректность полей одной записи выдачи."""
    if not record.reader_id or not record.book_id:
        raise ValueError("reader_id и book_id должны быть непустыми строками.")
    if record.days_overdue < 0:
        raise ValueError(f"days_overdue не может быть отрицательным: {record.days_overdue}")


def summarize_loans(
    block: list[LoanRecord],
) -> tuple[int, int, int, dict[str, tuple[int, int]]]:
    """Считает частичную статистику по блоку записей без общей памяти."""
    loans_count = 0
    overdue_count = 0
    overdue_days_sum = 0
    reader_stats: dict[str, tuple[int, int]] = {}

    for record in block:
        validate_record(record)
        loans_count += 1
        is_debt = (not record.returned) and (record.days_overdue > 0)
        debt_days = record.days_overdue if is_debt else 0
        if is_debt:
            overdue_count += 1
            overdue_days_sum += debt_days

        prev_loans, prev_debt_days = reader_stats.get(record.reader_id, (0, 0))
        reader_stats[record.reader_id] = (prev_loans + 1, prev_debt_days + debt_days)

    return loans_count, overdue_count, overdue_days_sum, reader_stats


def load_and_summarize_loans(
    block: list[LoanRecord],
) -> tuple[int, int, int, dict[str, tuple[int, int]]]:
    """Имитирует ожидание ввода-вывода перед обработкой блока."""
    sleep(0.05)
    return summarize_loans(block)


def combine_loans(
    parts: list[tuple[int, int, int, dict[str, tuple[int, int]]]],
) -> dict[str, object]:
    """Объединяет частичные результаты в итоговую статистику."""
    loans_count = 0
    overdue_count = 0
    overdue_days_sum = 0
    merged_readers: dict[str, tuple[int, int]] = {}

    for part_loans, part_overdue, part_days, part_readers in parts:
        loans_count += part_loans
        overdue_count += part_overdue
        overdue_days_sum += part_days
        for reader_id, (r_loans, r_days) in part_readers.items():
            cur_loans, cur_days = merged_readers.get(reader_id, (0, 0))
            merged_readers[reader_id] = (cur_loans + r_loans, cur_days + r_days)

    avg_overdue_days = (overdue_days_sum / overdue_count) if overdue_count else 0.0
    return {
        "loans_count": loans_count,
        "overdue_count": overdue_count,
        "overdue_days_sum": overdue_days_sum,
        "avg_overdue_days": round(avg_overdue_days, 4),
        "readers": dict(sorted(merged_readers.items())),
    }


def run_model(
    blocks: list[list[LoanRecord]],
    worker: Callable[[list[LoanRecord]], tuple[int, int, int, dict[str, tuple[int, int]]]],
    pool_cls: type[ThreadPoolExecutor] | type[ProcessPoolExecutor] | None = None,
    max_workers: int = 2,
) -> dict[str, object]:
    """Выполняет обработку блоков последовательно или через пул работников."""
    if max_workers < 1:
        raise ValueError("max_workers должен быть не меньше 1.")

    if pool_cls is None:
        parts = [worker(block) for block in blocks]
        return combine_loans(parts)

    try:
        with pool_cls(max_workers=max_workers) as executor:
            parts = list(executor.map(worker, blocks))
    except Exception as exc:
        raise RuntimeError(f"Ошибка при выполнении задач в {pool_cls.__name__}: {exc}") from exc

    return combine_loans(parts)


def measure_model(
    blocks: list[list[LoanRecord]],
    worker: Callable[[list[LoanRecord]], tuple[int, int, int, dict[str, tuple[int, int]]]],
    pool_cls: type[ThreadPoolExecutor] | type[ProcessPoolExecutor] | None = None,
    max_workers: int = 2,
    runs: int = 3,
) -> tuple[dict[str, object], list[float], float]:
    """Запускает модель runs раз и возвращает результат, замеры и медиану."""
    durations: list[float] = []
    last_result: dict[str, object] = {}

    for _ in range(runs):
        start = perf_counter()
        last_result = run_model(blocks, worker, pool_cls=pool_cls, max_workers=max_workers)
        durations.append(perf_counter() - start)

    return last_result, durations, median(durations)


def generate_loans(total_records: int, seed: int = 13) -> list[LoanRecord]:
    """Генерирует воспроизводимый список учебных записей выдачи книг."""
    rng = Random(seed)
    readers = [f"S{i:03d}" for i in range(1, 51)]
    books = [f"B{i:03d}" for i in range(1, 31)]
    records: list[LoanRecord] = []

    for _ in range(total_records):
        reader_id = rng.choice(readers)
        book_id = rng.choice(books)
        returned = rng.random() < 0.7
        days_overdue = 0 if returned and rng.random() < 0.85 else rng.randint(0, 21)
        records.append(
            LoanRecord(
                reader_id=reader_id,
                book_id=book_id,
                days_overdue=days_overdue,
                returned=returned,
            )
        )
    return records


def split_into_blocks(records: list[LoanRecord], block_size: int) -> list[list[LoanRecord]]:
    """Делит список записей на независимые блоки заданного размера."""
    if block_size < 1:
        raise ValueError("block_size должен быть не меньше 1.")
    return [records[i : i + block_size] for i in range(0, len(records), block_size)]


def summarize_summary(result: dict[str, object]) -> tuple[int, int, int, float, int]:
    """Короткий кортеж ключевых метрик для вывода и сравнения."""
    readers = result["readers"]
    assert isinstance(readers, dict)
    return (
        int(result["loans_count"]),
        int(result["overdue_count"]),
        int(result["overdue_days_sum"]),
        float(result["avg_overdue_days"]),
        len(readers),
    )


def reserve_copies(
    total_copies: int,
    requests: list[tuple[str, str]],
    max_workers: int = 4,
) -> tuple[int, int, list[tuple[str, str, bool]]]:
    """Безопасно резервирует ограниченный фонд экземпляров книг с использованием Lock."""
    if total_copies < 0:
        raise ValueError("total_copies не может быть отрицательным.")
    if max_workers < 1:
        raise ValueError("max_workers должен быть не меньше 1.")

    remaining = total_copies
    lock = Lock()

    def try_reserve(req: tuple[str, str]) -> tuple[str, str, bool]:
        nonlocal remaining
        student_id, book_id = req
        with lock:
            if remaining <= 0:
                return student_id, book_id, False
            remaining -= 1
            return student_id, book_id, True

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(try_reserve, requests))

    reserved_count = sum(1 for _, _, ok in results if ok)
    return reserved_count, remaining, results


def print_experiment(label: str, total_records: int, block_size: int, workers_list: list[int]) -> None:
    """Проводит эксперимент для заданного объёма данных и набора max_workers."""
    records = generate_loans(total_records=total_records, seed=13)
    blocks = split_into_blocks(records, block_size=block_size)
    expected = run_model(blocks, summarize_loans, pool_cls=None)
    expected_key = summarize_summary(expected)

    print(f"\n=== {label}: записей={total_records}, блоков={len(blocks)} ===")
    for workers in workers_list:
        seq_res, seq_times, seq_med = measure_model(blocks, summarize_loans, None, workers)
        proc_res, proc_times, proc_med = measure_model(
            blocks, summarize_loans, ProcessPoolExecutor, workers
        )
        io_seq_res, io_seq_times, io_seq_med = measure_model(
            blocks, load_and_summarize_loans, None, workers
        )
        io_thr_res, io_thr_times, io_thr_med = measure_model(
            blocks, load_and_summarize_loans, ThreadPoolExecutor, workers
        )

        for actual in (seq_res, proc_res, io_seq_res, io_thr_res):
            assert summarize_summary(actual) == expected_key

        print(
            f"workers={workers} | "
            f"CPU-посл мед={seq_med:.4f}s {[round(t, 4) for t in seq_times]} | "
            f"CPU-проц мед={proc_med:.4f}s {[round(t, 4) for t in proc_times]} | "
            f"I/O-посл мед={io_seq_med:.4f}s | "
            f"I/O-поток мед={io_thr_med:.4f}s {[round(t, 4) for t in io_thr_times]}"
        )


def _failing_worker(block: list[LoanRecord]):
    raise ValueError("Имитация сбоя работника")


class TestLibraryLab13(unittest.TestCase):
    """Модульные тесты для проверки логики варианта 4."""

    def test_empty_input(self) -> None:
        res = combine_loans([])
        self.assertEqual(res["loans_count"], 0)
        self.assertEqual(res["overdue_count"], 0)
        self.assertEqual(res["overdue_days_sum"], 0)
        self.assertEqual(res["avg_overdue_days"], 0.0)
        self.assertEqual(res["readers"], {})

    def test_single_overdue_record(self) -> None:
        records = [LoanRecord("S001", "B001", days_overdue=5, returned=False)]
        res = run_model([records], summarize_loans, None)
        self.assertEqual(res["loans_count"], 1)
        self.assertEqual(res["overdue_count"], 1)
        self.assertEqual(res["overdue_days_sum"], 5)
        self.assertEqual(res["avg_overdue_days"], 5.0)

    def test_unequal_blocks_and_empty_block(self) -> None:
        records = generate_loans(total_records=37, seed=13)
        blocks = [records[:10], [], records[10:13], records[13:]]
        expected = run_model([records], summarize_loans, None)
        actual_thr = run_model(blocks, summarize_loans, ThreadPoolExecutor, max_workers=2)
        actual_proc = run_model(blocks, summarize_loans, ProcessPoolExecutor, max_workers=2)
        self.assertEqual(actual_thr, expected)
        self.assertEqual(actual_proc, expected)

    def test_invalid_record_raises(self) -> None:
        bad = [LoanRecord("S001", "B001", days_overdue=-2, returned=False)]
        with self.assertRaises(ValueError):
            summarize_loans(bad)

    def test_worker_exception_propagates_cleanly(self) -> None:
        blocks = split_into_blocks(generate_loans(10, seed=13), 5)
        with self.assertRaises(RuntimeError):
            run_model(blocks, _failing_worker, ThreadPoolExecutor, max_workers=2)
        with self.assertRaises(RuntimeError):
            run_model(blocks, _failing_worker, ProcessPoolExecutor, max_workers=2)

    def test_lock_reservation_invariant(self) -> None:
        requests = [(f"S{i}", "B001") for i in range(25)]
        reserved, remaining, _ = reserve_copies(5, requests, max_workers=4)
        self.assertEqual(reserved, 5)
        self.assertEqual(remaining, 0)


def main() -> None:
    if "--test" in sys.argv:
        unittest.main(argv=[sys.argv[0]])
        return

    print("Эталонный расчёт (Вариант 4 — Библиотека):")
    sample_blocks = split_into_blocks(generate_loans(total_records=40_000, seed=13), 5_000)
    expected = run_model(sample_blocks, summarize_loans, None)
    print(
        f"Выдач: {expected['loans_count']}, "
        f"должников: {expected['overdue_count']}, "
        f"сумма дней просрочки: {expected['overdue_days_sum']}, "
        f"средний долг: {expected['avg_overdue_days']}"
    )

    print_experiment("Малый объём", total_records=20_000, block_size=5_000, workers_list=[1, 2, 4])
    print_experiment("Увеличенный объём", total_records=120_000, block_size=15_000, workers_list=[1, 2, 4])

    reserved, remaining, _ = reserve_copies(5, [(f"S{i:02d}", "B001") for i in range(20)], max_workers=4)
    assert reserved == 5 and remaining == 0
    print(f"\nРезервирование с Lock: выдано={reserved}, осталось={remaining}")


if __name__ == "__main__":
    main()