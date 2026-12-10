"""Лабораторная работа 14. Вариант 4: Планирование консультаций."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ConsultationRequest:
    """Заявка студента на консультацию (неизменяемая объектная модель)."""

    request_id: int
    student_name: str
    start_min: int
    end_min: int

    def __post_init__(self) -> None:
        if type(self.request_id) is not int or self.request_id <= 0:
            raise ValueError("ID заявки должен быть положительным целым числом.")
        if not isinstance(self.student_name, str) or not self.student_name.strip():
            raise ValueError("Имя студента не задано.")
        if type(self.start_min) is not int or type(self.end_min) is not int:
            raise ValueError("Границы интервала должны быть целыми числами в минутах.")
        if not (0 <= self.start_min < self.end_min <= 24 * 60):
            raise ValueError("Требуется 0 <= start_min < end_min <= 1440.")


def intervals_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    """Чистая функция: проверяет, пересекаются ли два полуинтервала [start, end)."""
    return a_start < b_end and b_start < a_end


def within_availability(
    req: ConsultationRequest,
    avail_start: int,
    avail_end: int,
) -> bool:
    """Чистая функция: проверяет, помещается ли заявка в окно доступности преподавателя."""
    return avail_start <= req.start_min and req.end_min <= avail_end


def policy_first_come_first_served(
    requests: tuple[ConsultationRequest, ...],
    confirmed: list[ConsultationRequest],
    avail_start: int,
    avail_end: int,
) -> tuple[bool, str]:
    """Политика 1: подтверждает первую по порядку заявку без пересечений и в окне доступности."""
    if not within_availability(req := requests[0], avail_start, avail_end):
        return False, "Вне окна доступности преподавателя"
    for item in confirmed:
        if intervals_overlap(req.start_min, req.end_min, item.start_min, item.end_min):
            return False, f"Пересечение с заявкой #{item.request_id}"
    return True, "Подтверждено (FIFO)"


def policy_shortest_first(
    requests: tuple[ConsultationRequest, ...],
    confirmed: list[ConsultationRequest],
    avail_start: int,
    avail_end: int,
) -> tuple[bool, str]:
    """Политика 2: короткие консультации имеют приоритет при выборе среди кандидатов."""
    req = requests[0]
    if not within_availability(req, avail_start, avail_end):
        return False, "Вне окна доступности преподавателя"
    for item in confirmed:
        if intervals_overlap(req.start_min, req.end_min, item.start_min, item.end_min):
            return False, f"Пересечение с заявкой #{item.request_id}"
    return True, "Подтверждено (короткий слот)"


SlotPolicy = Callable[
    [tuple[ConsultationRequest, ...], list[ConsultationRequest], int, int],
    tuple[bool, str],
]


def schedule_consultations(
    requests: tuple[ConsultationRequest, ...] | list[ConsultationRequest],
    avail_start: int,
    avail_end: int,
    policy: SlotPolicy = policy_first_come_first_served,
) -> tuple[list[ConsultationRequest], list[tuple[ConsultationRequest, str]]]:
    """Чистая функция распределения заявок на слоты; не изменяет входной набор."""
    if type(avail_start) is not int or type(avail_end) is not int:
        raise ValueError("Границы доступности должны быть целыми числами.")
    if not (0 <= avail_start < avail_end <= 24 * 60):
        raise ValueError("Некорректное окно доступности преподавателя.")

    ordered = tuple(requests)
    seen_ids: set[int] = set()
    for req in ordered:
        if req.request_id in seen_ids:
            raise ValueError(f"Повторяющийся ID заявки: {req.request_id}")
        seen_ids.add(req.request_id)

    if policy is policy_shortest_first:
        candidates = sorted(ordered, key=lambda r: (r.end_min - r.start_min, r.start_min, r.request_id))
    else:
        candidates = list(ordered)

    confirmed: list[ConsultationRequest] = []
    conflicts: list[tuple[ConsultationRequest, str]] = []

    for req in candidates:
        rest = (req,) + tuple(c for c in candidates if c.request_id != req.request_id)
        accepted, reason = policy(rest, confirmed, avail_start, avail_end)
        if accepted:
            confirmed.append(req)
        else:
            conflicts.append((req, reason))

    confirmed_sorted = sorted(confirmed, key=lambda r: (r.start_min, r.request_id))
    conflicts_sorted = sorted(conflicts, key=lambda pair: pair[0].request_id)
    return confirmed_sorted, conflicts_sorted


def parse_requests(csv_text: str) -> tuple[ConsultationRequest, ...]:
    """Преобразует CSV-текст (request_id,student_name,start_min,end_min) в кортеж заявок."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames != ["request_id", "student_name", "start_min", "end_min"]:
        raise ValueError("Неверный заголовок CSV.")

    parsed: list[ConsultationRequest] = []
    for line_no, row in enumerate(reader, start=2):
        try:
            if None in row or any(val is None for val in row.values()):
                raise ValueError("Неверное число полей в строке.")
            req_id = int(row["request_id"].strip())
            name = row["student_name"].strip()
            start_min = int(row["start_min"].strip())
            end_min = int(row["end_min"].strip())
            parsed.append(ConsultationRequest(req_id, name, start_min, end_min))
        except ValueError as err:
            raise ValueError(f"Строка {line_no}: {err}") from err

    return tuple(parsed)


def _expect_value_error(fn: Callable[[], object]) -> None:
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Ожидалось исключение ValueError.")


def run_tests() -> None:
    """Набор проверок контрактов, инвариантов, неизменности входа и сменных политик."""
    r1 = ConsultationRequest(1, "Алиса", 600, 645)   # 10:00-10:45 (45 мин)
    r2 = ConsultationRequest(2, "Тимур", 600, 620)   # 10:00-10:20 (20 мин)
    r3 = ConsultationRequest(3, "Дана", 630, 660)    # 10:30-11:00 (30 мин)
    r4 = ConsultationRequest(4, "Максим", 540, 570)  # 09:00-09:30 (вне окна 10:00-12:00)

    sample = (r1, r2, r3, r4)
    conf_fifo, conf_err_fifo = schedule_consultations(sample, 600, 720, policy_first_come_first_served)
    assert [r.request_id for r in conf_fifo] == [1, 3]
    assert len(conf_err_fifo) == 2

    # Повторный вызов и неизменность входного кортежа
    assert schedule_consultations(sample, 600, 720, policy_first_come_first_served) == (
        conf_fifo,
        conf_err_fifo,
    )
    assert sample == (r1, r2, r3, r4)

    # Замена политики без изменения модели и вывода
    conf_short, _ = schedule_consultations(sample, 600, 720, policy_shortest_first)
    assert [r.request_id for r in conf_short] == [2, 3]

    # Пустой набор и граничные значения минут (0 и 1440)
    assert schedule_consultations((), 600, 720) == ([], [])
    edge_req = ConsultationRequest(9, "Ева", 0, 1440)
    assert schedule_consultations((edge_req,), 0, 1440)[0] == [edge_req]

    # Ошибки валидации и дубликатов ID
    _expect_value_error(lambda: ConsultationRequest(0, "Алиса", 600, 630))
    _expect_value_error(lambda: ConsultationRequest(1, "   ", 600, 630))
    _expect_value_error(lambda: ConsultationRequest(1, "Алиса", 650, 620))
    _expect_value_error(lambda: schedule_consultations((r1, r1), 600, 720))
    _expect_value_error(lambda: parse_requests("bad,header\n1,Алиса,600,630"))


def _fmt_min(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def main() -> None:
    """Процедурная оболочка ввода-вывода."""
    run_tests()

    csv_input = (
        "request_id,student_name,start_min,end_min\n"
        "10,Алия,600,645\n"
        "11,Дамир,615,645\n"
        "12,Мадина,650,680\n"
        "13,Санжар,710,740\n"
    )

    try:
        requests = parse_requests(csv_input)
        confirmed, conflicts = schedule_consultations(
            requests,
            avail_start=600,
            avail_end=720,
            policy=policy_first_come_first_served,
        )
    except ValueError as exc:
        print(f"Ошибка данных: {exc}")
        return

    print("Подтверждённые консультации:")
    for item in confirmed:
        print(f"  #{item.request_id} {item.student_name}: {_fmt_min(item.start_min)}-{_fmt_min(item.end_min)}")

    print("Конфликты и отказы:")
    for item, reason in conflicts:
        print(f"  #{item.request_id} {item.student_name}: {reason}")


if __name__ == "__main__":
    main()