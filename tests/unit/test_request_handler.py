"""Модульные тесты обработчика запросов: маршрутизация и права доступа.

Тесты не обращаются к базе данных: проверяются только те ветки,
которые завершаются до выполнения SQL-запросов.
"""

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from server.handlers import request_handler
from server.handlers.request_handler import handle_request


def make_request(action, data=None, request_id="req-1"):
    return {"request_id": request_id, "action": action, "data": data or {}}


def login_as(role):
    """Создаёт сессию пользователя и возвращает её токен."""

    return request_handler._auth_service.sessions.create_session(
        {
            "id": 1 if role == "user" else 2,
            "username": role,
            "full_name": role.title(),
            "role": role,
        }
    )


class RoutingTests(unittest.TestCase):
    def test_ping(self):
        response = handle_request(make_request("ping"))

        self.assertTrue(response["success"])
        self.assertEqual(response["data"]["status"], "pong")
        self.assertEqual(response["request_id"], "req-1")

    def test_unknown_action(self):
        response = handle_request(make_request("make_coffee"))

        self.assertFalse(response["success"])
        self.assertEqual(response["error"]["code"], "UNKNOWN_ACTION")

    def test_request_id_is_returned(self):
        response = handle_request(make_request("ping", request_id="abc-42"))

        self.assertEqual(response["request_id"], "abc-42")


class AccessControlTests(unittest.TestCase):
    ADMIN_ACTIONS = (
        "get_statistics",
        "get_audit_log",
        "create_room",
        "update_room",
        "deactivate_room",
        "activate_room",
    )
    USER_ACTIONS = (
        "create_booking",
        "my_bookings",
        "room_schedule",
        "cancel_booking",
    )

    def test_admin_actions_require_login(self):
        for action in self.ADMIN_ACTIONS:
            with self.subTest(action=action):
                response = handle_request(make_request(action))

                self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_admin_actions_reject_invalid_token(self):
        for action in self.ADMIN_ACTIONS:
            with self.subTest(action=action):
                response = handle_request(
                    make_request(action, {"token": "несуществующий"})
                )

                self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_admin_actions_forbidden_for_regular_user(self):
        token = login_as("user")

        for action in self.ADMIN_ACTIONS:
            with self.subTest(action=action):
                response = handle_request(
                    make_request(action, {"token": token})
                )

                self.assertFalse(response["success"])
                self.assertEqual(response["error"]["code"], "FORBIDDEN")

    def test_booking_actions_require_login(self):
        for action in self.USER_ACTIONS:
            with self.subTest(action=action):
                response = handle_request(make_request(action))

                self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_token_must_be_a_string(self):
        response = handle_request(make_request("my_bookings", {"token": 123}))

        self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_logout_with_unknown_token(self):
        response = handle_request(make_request("logout", {"token": "нет"}))

        self.assertFalse(response["success"])
        self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_register_validation_error_is_reported(self):
        response = handle_request(
            make_request(
                "register",
                {"username": "ab", "password": "Secret123", "full_name": "Иван"},
            )
        )

        self.assertEqual(response["error"]["code"], "AUTH_ERROR")

    def test_login_requires_credentials(self):
        response = handle_request(make_request("login", {}))

        self.assertEqual(response["error"]["code"], "AUTH_ERROR")


class HelperTests(unittest.TestCase):
    def test_parse_datetime_with_offset(self):
        result = request_handler._parse_datetime(
            "2030-01-01T10:00:00+03:00", "start_time"
        )

        self.assertEqual(result.utcoffset().total_seconds(), 3 * 3600)

    def test_parse_datetime_with_z_suffix(self):
        result = request_handler._parse_datetime(
            "2030-01-01T10:00:00Z", "start_time"
        )

        self.assertEqual(result.tzinfo, timezone.utc)

    def test_parse_datetime_requires_timezone(self):
        with self.assertRaises(ValueError):
            request_handler._parse_datetime("2030-01-01T10:00:00", "start_time")

    def test_parse_datetime_rejects_garbage(self):
        for value in ("вчера", "", None, 12345, ["2030-01-01"]):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    request_handler._parse_datetime(value, "start_time")

    def test_serialize_converts_database_types(self):
        value = {
            "when": datetime(2030, 1, 1, 10, 0, tzinfo=timezone.utc),
            "price": Decimal("12.50"),
            "items": [{"day": datetime(2030, 1, 2, tzinfo=timezone.utc).date()}],
            "plain": "текст",
        }

        result = request_handler._serialize(value)

        self.assertEqual(result["when"], "2030-01-01T10:00:00+00:00")
        self.assertEqual(result["price"], 12.5)
        self.assertEqual(result["items"][0]["day"], "2030-01-02")
        self.assertEqual(result["plain"], "текст")


if __name__ == "__main__":
    unittest.main()
