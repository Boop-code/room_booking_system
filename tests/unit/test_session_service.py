"""Модульные тесты хранилища сессий."""

import threading
import unittest

from server.services.session_service import SessionService

USER = {
    "id": 1,
    "username": "ivan",
    "full_name": "Иван Петров",
    "role": "user",
}


class SessionServiceTests(unittest.TestCase):
    def setUp(self):
        self.sessions = SessionService()

    def test_create_and_get(self):
        token = self.sessions.create_session(USER)
        user = self.sessions.get_user(token)

        self.assertEqual(user["user_id"], 1)
        self.assertEqual(user["role"], "user")

    def test_tokens_are_unique_and_long(self):
        tokens = {self.sessions.create_session(USER) for _ in range(100)}

        self.assertEqual(len(tokens), 100)
        self.assertTrue(all(len(token) >= 32 for token in tokens))

    def test_unknown_token(self):
        self.assertIsNone(self.sessions.get_user("unknown"))

    def test_delete(self):
        token = self.sessions.create_session(USER)

        self.assertTrue(self.sessions.delete_session(token))
        self.assertFalse(self.sessions.delete_session(token))
        self.assertIsNone(self.sessions.get_user(token))

    def test_returned_data_is_a_copy(self):
        token = self.sessions.create_session(USER)

        self.sessions.get_user(token)["role"] = "admin"

        self.assertEqual(self.sessions.get_user(token)["role"], "user")

    def test_concurrent_session_creation(self):
        tokens = []
        lock = threading.Lock()

        def worker():
            for _ in range(50):
                token = self.sessions.create_session(USER)
                with lock:
                    tokens.append(token)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(len(set(tokens)), 400)
        self.assertTrue(
            all(self.sessions.get_user(token) is not None for token in tokens)
        )


if __name__ == "__main__":
    unittest.main()
