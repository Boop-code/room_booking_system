"""Модульные тесты сервиса помещений (без базы данных)."""

import unittest
from datetime import datetime, timedelta, timezone

from server.services.room_service import RoomError, RoomService


class FakeRoomRepository:
    def __init__(self):
        self.update_result = {"id": 1}
        self.deactivate_result = {"id": 1, "is_active": False}
        self.activate_result = {"id": 1, "is_active": True}
        self.calls = []

    def get_all(self, **kwargs):
        self.calls.append(("get_all", kwargs))
        return []

    def get_available(self, **kwargs):
        self.calls.append(("get_available", kwargs))
        return [{"id": 1}]

    def create(self, **kwargs):
        self.calls.append(("create", kwargs))
        return {"id": 1, **kwargs}

    def update(self, **kwargs):
        self.calls.append(("update", kwargs))
        return self.update_result

    def deactivate(self, **kwargs):
        self.calls.append(("deactivate", kwargs))
        return self.deactivate_result

    def activate(self, **kwargs):
        self.calls.append(("activate", kwargs))
        return self.activate_result


def future(hours=24):
    return datetime.now(timezone.utc) + timedelta(hours=hours)


class RoomFiltersTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeRoomRepository()
        self.service = RoomService(self.repository)

    def test_get_rooms_passes_filters(self):
        self.service.get_rooms(category_id=2, min_capacity=30)

        name, kwargs = self.repository.calls[-1]
        self.assertEqual(name, "get_all")
        self.assertEqual(kwargs["category_id"], 2)
        self.assertEqual(kwargs["min_capacity"], 30)
        self.assertTrue(kwargs["is_active"])

    def test_invalid_filters(self):
        for arguments in (
            {"category_id": 0},
            {"category_id": "1"},
            {"min_capacity": -5},
            {"min_capacity": True},
            {"is_active": "yes"},
        ):
            with self.subTest(arguments=arguments):
                with self.assertRaises(ValueError):
                    self.service.get_rooms(**arguments)


class FindAvailableRoomsTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeRoomRepository()
        self.service = RoomService(self.repository)

    def test_successful_search(self):
        start = future(24)

        rooms = self.service.find_available_rooms(
            start, start + timedelta(hours=2), category_id=1, min_capacity=20
        )

        self.assertEqual(rooms, [{"id": 1}])
        self.assertEqual(self.repository.calls[-1][0], "get_available")

    def test_end_must_be_after_start(self):
        start = future(24)

        with self.assertRaises(ValueError):
            self.service.find_available_rooms(start, start)

    def test_start_must_be_in_future(self):
        start = future(-2)

        with self.assertRaises(ValueError):
            self.service.find_available_rooms(start, start + timedelta(hours=1))

    def test_timezone_is_required(self):
        start = datetime.now() + timedelta(days=1)

        with self.assertRaises(ValueError):
            self.service.find_available_rooms(start, start + timedelta(hours=1))

    def test_dates_must_be_datetimes(self):
        with self.assertRaises(ValueError):
            self.service.find_available_rooms("завтра", "послезавтра")


class RoomManagementTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeRoomRepository()
        self.service = RoomService(self.repository)

    def create(self, **overrides):
        arguments = {
            "name": "Лаборатория",
            "room_number": "305",
            "category_id": 4,
            "capacity": 15,
            "user_id": 1,
            "description": "Описание",
        }
        arguments.update(overrides)
        return self.service.create_room(**arguments)

    def test_create_room_trims_values(self):
        room = self.create(name="  Лаб  ", room_number=" 12 ", description="  ")

        self.assertEqual(room["name"], "Лаб")
        self.assertEqual(room["room_number"], "12")
        self.assertIsNone(room["description"])

    def test_create_room_validation(self):
        for overrides in (
            {"name": ""},
            {"name": "   "},
            {"name": "а" * 151},
            {"room_number": ""},
            {"room_number": "1" * 31},
            {"category_id": 0},
            {"capacity": 0},
            {"capacity": -3},
            {"capacity": "15"},
            {"capacity": True},
            {"description": 123},
            {"user_id": 0},
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    self.create(**overrides)

        self.assertEqual(self.repository.calls, [])

    def test_update_room(self):
        room = self.service.update_room(
            room_id=1,
            name="Новое имя",
            room_number="1",
            category_id=1,
            capacity=10,
            user_id=1,
        )

        self.assertEqual(room, {"id": 1})

    def test_update_missing_room(self):
        self.repository.update_result = None

        with self.assertRaises(RoomError):
            self.service.update_room(
                room_id=99,
                name="X",
                room_number="1",
                category_id=1,
                capacity=10,
                user_id=1,
            )

    def test_deactivate_room(self):
        room = self.service.deactivate_room(1, 1)

        self.assertFalse(room["is_active"])

    def test_deactivate_missing_room(self):
        self.repository.deactivate_result = None

        with self.assertRaises(RoomError):
            self.service.deactivate_room(1, 1)

    def test_deactivate_validates_ids(self):
        with self.assertRaises(ValueError):
            self.service.deactivate_room(0, 1)

    def test_activate_room(self):
        room = self.service.activate_room(1, 1)

        self.assertTrue(room["is_active"])
        self.assertEqual(self.repository.calls[-1][0], "activate")

    def test_activate_missing_or_already_active_room(self):
        self.repository.activate_result = None

        with self.assertRaises(RoomError):
            self.service.activate_room(1, 1)

    def test_activate_validates_ids(self):
        with self.assertRaises(ValueError):
            self.service.activate_room(0, 1)

        with self.assertRaises(ValueError):
            self.service.activate_room(1, True)


if __name__ == "__main__":
    unittest.main()
