"""Вычисление свободных временных интервалов помещения.

Модуль не зависит ни от Qt, ни от базы данных, поэтому его можно
использовать и на клиенте, и на сервере, а также тестировать отдельно.
"""

from datetime import date, datetime, time, timedelta
from typing import Any, Iterable

Interval = tuple[datetime, datetime]

DEFAULT_WORKING_HOURS: tuple[time, time] = (time(8, 0), time(22, 0))


def parse_datetime(value: Any) -> datetime | None:
    """Разбирает дату и время в формате ISO 8601 (нужен часовой пояс).

    Возвращает None, если значение некорректно или без часового пояса.
    """

    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str) and value:
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        try:
            result = datetime.fromisoformat(normalized)
        except ValueError:
            return None
    else:
        return None

    if result.tzinfo is None or result.utcoffset() is None:
        return None

    return result


def extract_busy_intervals(
    bookings: Iterable[dict[str, Any]],
) -> list[Interval]:
    """Возвращает занятые интервалы по списку бронирований сервера.

    Отменённые бронирования и записи с некорректными датами пропускаются.
    """

    intervals: list[Interval] = []

    for booking in bookings:
        if booking.get("status", "active") != "active":
            continue

        start = parse_datetime(booking.get("start_time"))
        end = parse_datetime(booking.get("end_time"))

        if start is None or end is None or end <= start:
            continue

        intervals.append((start, end))

    return intervals


def merge_intervals(intervals: Iterable[Interval]) -> list[Interval]:
    """Объединяет пересекающиеся и соприкасающиеся интервалы."""

    ordered = sorted(intervals, key=lambda item: (item[0], item[1]))
    merged: list[Interval] = []

    for start, end in ordered:
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))

    return merged


def _daily_windows(
    start: datetime,
    end: datetime,
    working_hours: tuple[time, time] | None,
) -> list[Interval]:
    """Делит период на рабочие окна по дням."""

    if working_hours is None:
        return [(start, end)]

    open_time, close_time = working_hours
    windows: list[Interval] = []

    current_day: date = start.date()
    last_day: date = end.date()

    while current_day <= last_day:
        day_open = datetime.combine(
            current_day, open_time, tzinfo=start.tzinfo
        )
        day_close = datetime.combine(
            current_day, close_time, tzinfo=start.tzinfo
        )

        window_start = max(day_open, start)
        window_end = min(day_close, end)

        if window_end > window_start:
            windows.append((window_start, window_end))

        current_day += timedelta(days=1)

    return windows


def find_free_intervals(
    busy: Iterable[Interval],
    start: datetime,
    end: datetime,
    working_hours: tuple[time, time] | None = DEFAULT_WORKING_HOURS,
    min_duration: timedelta = timedelta(minutes=1),
) -> list[Interval]:
    """Находит свободные интервалы внутри периода [start, end].

    :param busy: занятые интервалы (могут пересекаться и идти не по порядку);
    :param start: начало периода (с часовым поясом);
    :param end: конец периода (с часовым поясом);
    :param working_hours: рабочее время помещения; None — круглосуточно;
    :param min_duration: минимальная длина возвращаемого интервала.
    """

    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Границы периода должны содержать часовой пояс.")

    if end <= start:
        raise ValueError("Конец периода должен быть позже его начала.")

    merged_busy = merge_intervals(busy)
    free: list[Interval] = []

    for window_start, window_end in _daily_windows(
        start, end, working_hours
    ):
        cursor = window_start

        for busy_start, busy_end in merged_busy:
            if busy_end <= cursor:
                continue

            if busy_start >= window_end:
                break

            if busy_start > cursor:
                free.append((cursor, busy_start))

            cursor = max(cursor, busy_end)

            if cursor >= window_end:
                break

        if cursor < window_end:
            free.append((cursor, window_end))

    return [
        (free_start, free_end)
        for free_start, free_end in free
        if free_end - free_start >= min_duration
    ]


def format_interval(interval: Interval) -> str:
    """Форматирует интервал в локальном времени: «01.12 08:00–10:30»."""

    start, end = interval
    start = start.astimezone()
    end = end.astimezone()

    if start.date() == end.date():
        return (
            f"{start:%d.%m %H:%M}–{end:%H:%M}"
        )

    return f"{start:%d.%m %H:%M} – {end:%d.%m %H:%M}"
