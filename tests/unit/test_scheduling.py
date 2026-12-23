"""Модульные тесты вычисления свободных интервалов."""

import unittest
from datetime import datetime, time, timedelta, timezone

from shared.scheduling import (
    extract_busy_intervals,
    find_free_intervals,
    merge_intervals,
    parse_datetime,
)

TZ = timezone(timedelta(hours=3))


def at(hour, minute=0, day=2):
    return datetime(2026, 12, day, hour, minute, tzinfo=TZ)


class MergeIntervalsTests(unittest.TestCase):
    def test_overlapping_intervals_are_merged(self):
        result = merge_intervals([(at(10), at(12)), (at(11), at(13))])

        self.assertEqual(result, [(at(10), at(13))])

    def test_touching_intervals_are_merged(self):
        result = merge_intervals([(at(10), at(11)), (at(11), at(12))])

        self.assertEqual(result, [(at(10), at(12))])

    def test_unsorted_input(self):
        result = merge_intervals([(at(15), at(16)), (at(9), at(10))])

        self.assertEqual(result, [(at(9), at(10)), (at(15), at(16))])

    def test_nested_interval(self):
        result = merge_intervals([(at(9), at(18)), (at(10), at(11))])

        self.assertEqual(result, [(at(9), at(18))])

    def test_empty(self):
        self.assertEqual(merge_intervals([]), [])


class ParseDatetimeTests(unittest.TestCase):
    def test_valid_values(self):
        self.assertIsNotNone(parse_datetime("2026-12-02T10:00:00+03:00"))
        self.assertIsNotNone(parse_datetime("2026-12-02T10:00:00Z"))

    def test_invalid_values(self):
        for value in (None, "", "вчера", 5, "2026-12-02T10:00:00"):
            with self.subTest(value=value):
                self.assertIsNone(parse_datetime(value))


class ExtractBusyIntervalsTests(unittest.TestCase):
    def test_cancelled_bookings_are_skipped(self):
        bookings = [
            {
                "status": "active",
                "start_time": at(10).isoformat(),
                "end_time": at(11).isoformat(),
            },
            {
                "status": "cancelled",
                "start_time": at(12).isoformat(),
                "end_time": at(13).isoformat(),
            },
        ]

        self.assertEqual(
            extract_busy_intervals(bookings),
            [(at(10), at(11))],
        )

    def test_invalid_records_are_skipped(self):
        bookings = [
            {"start_time": "не дата", "end_time": at(11).isoformat()},
            {"start_time": at(12).isoformat(), "end_time": at(11).isoformat()},
            {"start_time": "2026-12-02T10:00:00", "end_time": at(11).isoformat()},
            {},
        ]

        self.assertEqual(extract_busy_intervals(bookings), [])

    def test_z_suffix_is_supported(self):
        bookings = [
            {
                "start_time": "2026-12-02T10:00:00Z",
                "end_time": "2026-12-02T11:00:00Z",
            }
        ]

        self.assertEqual(len(extract_busy_intervals(bookings)), 1)


class FindFreeIntervalsTests(unittest.TestCase):
    def test_no_bookings_whole_working_day_is_free(self):
        result = find_free_intervals([], at(0), at(23, 59))

        self.assertEqual(result, [(at(8), at(22))])

    def test_gaps_between_bookings(self):
        busy = [(at(10), at(12)), (at(15), at(16))]

        result = find_free_intervals(busy, at(0), at(23, 59))

        self.assertEqual(
            result,
            [(at(8), at(10)), (at(12), at(15)), (at(16), at(22))],
        )

    def test_overlapping_busy_intervals(self):
        busy = [(at(10), at(12)), (at(11), at(13))]

        result = find_free_intervals(busy, at(0), at(23, 59))

        self.assertEqual(result, [(at(8), at(10)), (at(13), at(22))])

    def test_fully_booked_period(self):
        result = find_free_intervals([(at(9), at(10))], at(9), at(10))

        self.assertEqual(result, [])

    def test_period_inside_free_time(self):
        result = find_free_intervals([], at(9), at(10))

        self.assertEqual(result, [(at(9), at(10))])

    def test_booking_outside_period_is_ignored(self):
        result = find_free_intervals([(at(18), at(19))], at(9), at(10))

        self.assertEqual(result, [(at(9), at(10))])

    def test_without_working_hours_the_period_is_used_as_is(self):
        result = find_free_intervals(
            [(at(1), at(2))],
            at(0),
            at(4),
            working_hours=None,
        )

        self.assertEqual(result, [(at(0), at(1)), (at(2), at(4))])

    def test_multi_day_period_is_split_by_days(self):
        result = find_free_intervals(
            [],
            at(0, day=2),
            at(23, 59, day=3),
            working_hours=(time(9), time(18)),
        )

        self.assertEqual(
            result,
            [(at(9, day=2), at(18, day=2)), (at(9, day=3), at(18, day=3))],
        )

    def test_booking_spanning_midnight(self):
        busy = [(at(20, day=2), at(10, day=3))]

        result = find_free_intervals(
            busy,
            at(0, day=2),
            at(23, 59, day=3),
        )

        self.assertEqual(
            result,
            [
                (at(8, day=2), at(20, day=2)),
                (at(10, day=3), at(22, day=3)),
            ],
        )

    def test_min_duration_filters_short_gaps(self):
        busy = [(at(8), at(9)), (at(9, 10), at(22))]

        result = find_free_intervals(
            busy,
            at(0),
            at(23, 59),
            min_duration=timedelta(minutes=30),
        )

        self.assertEqual(result, [])

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            find_free_intervals([], datetime(2026, 12, 2, 9), at(10))

    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValueError):
            find_free_intervals([], at(10), at(9))


if __name__ == "__main__":
    unittest.main()
