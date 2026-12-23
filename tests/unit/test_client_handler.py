"""Тесты TCP-обработчика клиента на паре соединённых сокетов."""

import json
import socket
import threading
import unittest

from server.network.client_handler import handle_client


class ClientHandlerTests(unittest.TestCase):
    def setUp(self):
        self.server_side, self.client_side = socket.socketpair()
        self.client_side.settimeout(5)

        self.thread = threading.Thread(
            target=handle_client,
            args=(self.server_side, ("127.0.0.1", 0)),
            daemon=True,
        )
        self.thread.start()

        self.reader = self.client_side.makefile("r", encoding="utf-8")

    def tearDown(self):
        self.reader.close()
        self.client_side.close()
        self.thread.join(timeout=5)

    def send(self, payload):
        if not isinstance(payload, str):
            payload = json.dumps(payload, ensure_ascii=False)

        self.client_side.sendall((payload + "\n").encode("utf-8"))

    def receive(self):
        return json.loads(self.reader.readline())

    def test_ping(self):
        self.send({"request_id": "1", "action": "ping"})

        response = self.receive()

        self.assertTrue(response["success"])
        self.assertEqual(response["request_id"], "1")

    def test_several_requests_in_one_connection(self):
        for number in range(5):
            self.send({"request_id": str(number), "action": "ping"})

            self.assertEqual(self.receive()["request_id"], str(number))

    def test_invalid_json_does_not_close_connection(self):
        self.send("{это не json")

        error = self.receive()
        self.assertFalse(error["success"])
        self.assertEqual(error["error"]["code"], "INVALID_REQUEST")

        self.send({"request_id": "2", "action": "ping"})
        self.assertTrue(self.receive()["success"])

    def test_missing_action(self):
        self.send({"request_id": "3"})

        self.assertEqual(self.receive()["error"]["code"], "INVALID_REQUEST")

    def test_unknown_action(self):
        self.send({"request_id": "4", "action": "unknown"})

        self.assertEqual(self.receive()["error"]["code"], "UNKNOWN_ACTION")

    def test_unicode_is_preserved(self):
        self.send({"request_id": "Привет", "action": "ping"})

        self.assertEqual(self.receive()["request_id"], "Привет")

    def test_handler_finishes_when_client_disconnects(self):
        self.client_side.shutdown(socket.SHUT_WR)
        self.thread.join(timeout=5)

        self.assertFalse(self.thread.is_alive())


if __name__ == "__main__":
    unittest.main()
