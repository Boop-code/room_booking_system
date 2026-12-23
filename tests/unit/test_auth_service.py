"""Модульные тесты регистрации и авторизации (без базы данных)."""

import unittest

from psycopg.errors import UniqueViolation

from server.services.auth_service import AuthenticationError, AuthService
from server.services.session_service import SessionService


class FakeUserRepository:
    """Хранит пользователей в памяти."""

    def __init__(self):
        self.users = {}

    def get_by_username(self, username):
        return self.users.get(username)

    def create(self, username, password_hash, full_name):
        if username in self.users:
            raise UniqueViolation("duplicate")

        user = {
            "id": len(self.users) + 1,
            "username": username,
            "password_hash": password_hash,
            "full_name": full_name,
            "role": "user",
        }
        self.users[username] = user

        return {
            key: user[key] for key in ("id", "username", "full_name", "role")
        }


class AuthServiceTests(unittest.TestCase):
    def setUp(self):
        self.repository = FakeUserRepository()
        self.service = AuthService(self.repository, SessionService())

    def register(self, username="ivan", password="Secret123", full_name="Иван Петров"):
        return self.service.register(username, password, full_name)

    # Регистрация.

    def test_register(self):
        user = self.register()

        self.assertEqual(user["username"], "ivan")
        self.assertEqual(user["role"], "user")

    def test_username_is_normalized(self):
        user = self.register(username="  IvAn  ")

        self.assertEqual(user["username"], "ivan")

    def test_password_is_not_stored_in_plain_text(self):
        self.register(password="Secret123")

        stored = self.repository.users["ivan"]["password_hash"]
        self.assertNotEqual(stored, "Secret123")
        self.assertNotIn("Secret123", stored)

    def test_duplicate_username(self):
        self.register()

        with self.assertRaises(AuthenticationError):
            self.register()

    def test_invalid_username(self):
        for value in ("ab", "a" * 33, "иван", "bad name", "bad@name", ""):
            with self.subTest(value=value):
                with self.assertRaises(AuthenticationError):
                    self.register(username=value)

    def test_invalid_password(self):
        for value in ("short", "1234567", "a" * 129):
            with self.subTest(length=len(value)):
                with self.assertRaises(AuthenticationError):
                    self.register(password=value)

    def test_invalid_full_name(self):
        for value in ("", " ", "а", "а" * 121):
            with self.subTest(length=len(value)):
                with self.assertRaises(AuthenticationError):
                    self.register(full_name=value)

    def test_non_string_values(self):
        with self.assertRaises(AuthenticationError):
            self.service.register(123, "Secret123", "Иван")

        with self.assertRaises(AuthenticationError):
            self.service.register("ivan", None, "Иван")

    # Вход и выход.

    def test_login_success(self):
        self.register()

        result = self.service.login("ivan", "Secret123")

        self.assertTrue(result["token"])
        self.assertEqual(result["user"]["username"], "ivan")
        self.assertNotIn("password_hash", result["user"])

    def test_login_is_case_insensitive_for_username(self):
        self.register()

        self.assertTrue(self.service.login("IVAN", "Secret123")["token"])

    def test_login_wrong_password(self):
        self.register()

        with self.assertRaises(AuthenticationError):
            self.service.login("ivan", "WrongPassword")

    def test_login_unknown_user(self):
        with self.assertRaises(AuthenticationError):
            self.service.login("nobody", "Secret123")

    def test_login_requires_both_fields(self):
        for username, password in (("", "x"), ("ivan", ""), (None, "x"), ("ivan", None)):
            with self.subTest(username=username, password=password):
                with self.assertRaises(AuthenticationError):
                    self.service.login(username, password)

    def test_error_message_does_not_reveal_whether_user_exists(self):
        self.register()

        with self.assertRaises(AuthenticationError) as wrong_password:
            self.service.login("ivan", "WrongPassword")

        with self.assertRaises(AuthenticationError) as unknown_user:
            self.service.login("nobody", "WrongPassword")

        self.assertEqual(str(wrong_password.exception), str(unknown_user.exception))

    def test_session_is_created_on_login_and_removed_on_logout(self):
        self.register()
        token = self.service.login("ivan", "Secret123")["token"]

        self.assertIsNotNone(self.service.sessions.get_user(token))

        self.assertTrue(self.service.logout(token))
        self.assertIsNone(self.service.sessions.get_user(token))

    def test_logout_twice_fails(self):
        self.register()
        token = self.service.login("ivan", "Secret123")["token"]
        self.service.logout(token)

        with self.assertRaises(AuthenticationError):
            self.service.logout(token)

    def test_logout_requires_token(self):
        with self.assertRaises(AuthenticationError):
            self.service.logout("")


if __name__ == "__main__":
    unittest.main()
