"""Модульные тесты бизнес-логики бронирования (без базы данных)."""

import unittest
from datetime import datetime, timedelta, timezone

from psycopg.errors import ExclusionViolation

from server.services.booking_service import BookingError, BookingService


class FakeBookingRepository:
    """Заглушка репозитория: хранит вызовы и возвращает заданные данные."""

    def __init__(self):
        self.room = {
            "id": 1,
            "name": "Аудитория",
            "room_number": "101",
            "is_active": True,
        }
        self.user_found = True
        self.raise_overlap = False
        self.cancel_result = {"id": 5, "status": "cancelled"}
        self.created = []

    def get_room_for_booking(self, room_id):
        return self.room

    def user_exists(self, user_id):
        return self.user_found

    def create(self, **kwargs):
        if self.raise_overlap:
            raise ExclusionViolation("overlap")
        self.created.append(kwargs)
        return {"id": 10, **kwargs}

    def cancel(self, booking_id, user_id):
        return self.cancel_result

    def get_user_bookings(self, user_id, include_cancelled):
        return [{"user_id": user_id, "include_cancelled": include_cancelled}]

    def get_room_schedule(self, **kwargs):
        return [kwargs]

    def get_by_id(self, booking_id):
        return {"id": booking_id}


def future(hours=24):
    return datetime.now(timezone.utc) + timedelta(hours=hours)


class CreateBookingTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeBookingRepository()
        self.service = BookingService(self.repository)

    def create(self, **overrides):
        start = future(24)
        arguments = {
            "room_id": 1,
            "user_id": 2,
            "start_time": start,
            "end_time": start + timedelta(hours=2),
            "purpose": "Лабораторная работа",
        }
        arguments.update(overrides)
        return self.service.create_booking(**arguments)

    def test_successful_booking(self):
        booking = self.create()

        self.assertEqual(booking["id"], 10)
        self.assertEqual(len(self.repository.created), 1)
        self.assertEqual(self.repository.created[0]["room_id"], 1)
        self.assertEqual(self.repository.created[0]["user_id"], 2)

    def test_purpose_is_stripped(self):
        self.create(purpose="  Лекция  ")

        self.assertEqual(self.repository.created[0]["purpose"], "Лекция")

    def test_invalid_room_id(self):
        for value in (0, -1, True, "1", None, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(BookingError):
                    self.create(room_id=value)

    def test_invalid_user_id(self):
        with self.assertRaises(BookingError):
            self.create(user_id=0)

    def test_naive_datetime_is_rejected(self):
        naive = datetime.now() + timedelta(days=1)

        with self.assertRaises(BookingError):
            self.create(start_time=naive, end_time=naive + timedelta(hours=1))

    def test_non_datetime_is_rejected(self):
        with self.assertRaises(BookingError):
            self.create(start_time="2030-01-01T10:00:00+00:00")

    def test_end_must_be_after_start(self):
        start = future(24)

        with self.assertRaises(BookingError):
            self.create(start_time=start, end_time=start)

        with self.assertRaises(BookingError):
            self.create(start_time=start, end_time=start - timedelta(hours=1))

    def test_booking_in_the_past_is_rejected(self):
        start = datetime.now(timezone.utc) - timedelta(hours=2)

        with self.assertRaises(BookingError):
            self.create(start_time=start, end_time=start + timedelta(hours=1))

    def test_empty_purpose_is_rejected(self):
        for value in ("", "   "):
            with self.subTest(value=value):
                with self.assertRaises(BookingError):
                    self.create(purpose=value)

    def test_purpose_must_be_string(self):
        with self.assertRaises(BookingError):
            self.create(purpose=123)

    def test_purpose_length_limit(self):
        self.create(purpose="а" * 500)

        with self.assertRaises(BookingError):
            self.create(purpose="а" * 501)

    def test_room_not_found(self):
        self.repository.room = None

        with self.assertRaises(BookingError):
            self.create()

    def test_inactive_room(self):
        self.repository.room = {**self.repository.room, "is_active": False}

        with self.assertRaises(BookingError):
            self.create()

    def test_user_not_found(self):
        self.repository.user_found = False

        with self.assertRaises(BookingError):
            self.create()

    def test_overlapping_booking_is_reported_to_user(self):
        self.repository.raise_overlap = True

        with self.assertRaises(BookingError) as context:
            self.create()

        self.assertIn("забронировано", str(context.exception))

    def test_nothing_is_saved_when_validation_fails(self):
        with self.assertRaises(BookingError):
            self.create(purpose="")

        self.assertEqual(self.repository.created, [])


class CancelAndQueryTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeBookingRepository()
        self.service = BookingService(self.repository)

    def test_cancel_booking(self):
        result = self.service.cancel_booking(5, 2)

        self.assertEqual(result["status"], "cancelled")

    def test_cancel_foreign_or_missing_booking(self):
        self.repository.cancel_result = None

        with self.assertRaises(BookingError):
            self.service.cancel_booking(5, 2)

    def test_cancel_validates_ids(self):
        with self.assertRaises(BookingError):
            self.service.cancel_booking(0, 2)

        with self.assertRaises(BookingError):
            self.service.cancel_booking(5, "2")

    def test_get_user_bookings(self):
        result = self.service.get_user_bookings(2, include_cancelled=True)

        self.assertTrue(result[0]["include_cancelled"])

    def test_include_cancelled_must_be_bool(self):
        with self.assertRaises(BookingError):
            self.service.get_user_bookings(2, include_cancelled="yes")

    def test_room_schedule(self):
        start = future(1)
        end = start + timedelta(hours=5)

        result = self.service.get_room_schedule(1, start, end)

        self.assertEqual(result[0]["room_id"], 1)

    def test_room_schedule_period_must_be_valid(self):
        start = future(1)

        with self.assertRaises(BookingError):
            self.service.get_room_schedule(1, start, start)


if __name__ == "__main__":
    unittest.main()
