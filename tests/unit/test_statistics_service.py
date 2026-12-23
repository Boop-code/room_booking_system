"""Модульные тесты сервиса статистики (без базы данных)."""

import unittest
from datetime import datetime, timedelta, timezone

from server.services.statistics_service import (
    StatisticsError,
    StatisticsService,
)


class FakeStatisticsRepository:
    def get_room_occupancy(self, start, end):
        return [{"room_id": 1, "occupancy_percent": 12.5}]

    def get_bookings_by_category(self, start, end):
        return [{"category_id": 1, "total_bookings": 3}]

    def get_popular_hours(self, start, end):
        return [{"hour": 10, "booking_count": 4}]


NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


class StatisticsServiceTests(unittest.TestCase):
    def setUp(self):
        self.service = StatisticsService(FakeStatisticsRepository())

    def test_full_statistics_structure(self):
        result = self.service.get_full_statistics(NOW, NOW + timedelta(days=7))

        self.assertEqual(
            set(result),
            {"period", "room_occupancy", "bookings_by_category", "popular_hours"},
        )
        self.assertEqual(result["popular_hours"][0]["hour"], 10)
        self.assertIn("start_time", result["period"])

    def test_individual_methods(self):
        end = NOW + timedelta(days=1)

        self.assertEqual(len(self.service.get_room_occupancy(NOW, end)), 1)
        self.assertEqual(len(self.service.get_bookings_by_category(NOW, end)), 1)
        self.assertEqual(len(self.service.get_popular_hours(NOW, end)), 1)

    def test_end_must_be_after_start(self):
        with self.assertRaises(StatisticsError):
            self.service.get_full_statistics(NOW, NOW)

        with self.assertRaises(StatisticsError):
            self.service.get_full_statistics(NOW, NOW - timedelta(days=1))

    def test_timezone_is_required(self):
        naive = datetime(2026, 12, 1)

        with self.assertRaises(StatisticsError):
            self.service.get_full_statistics(naive, NOW)

        with self.assertRaises(StatisticsError):
            self.service.get_full_statistics(NOW, naive + timedelta(days=1))

    def test_non_datetime_values(self):
        with self.assertRaises(StatisticsError):
            self.service.get_full_statistics("2026-12-01", NOW)


if __name__ == "__main__":
    unittest.main()
