"""Тесты многопоточного TCP-сервера на реальных сокетах."""

import json
import socket
import threading
import time
import unittest

from server.network.tcp_server import TCPServer


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_until_listening(port, timeout=5.0):
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return
        except OSError:
            time.sleep(0.05)

    raise TimeoutError("Сервер не запустился.")


def ask(connection, reader, request):
    connection.sendall((json.dumps(request) + "\n").encode("utf-8"))
    return json.loads(reader.readline())


class TCPServerTests(unittest.TestCase):
    def setUp(self):
        self.port = free_port()
        self.server = TCPServer("127.0.0.1", self.port, max_workers=8)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        wait_until_listening(self.port)

    def tearDown(self):
        self.server.stop()
        self.thread.join(timeout=10)

    def test_server_answers_ping(self):
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as c:
            with c.makefile("r", encoding="utf-8") as reader:
                response = ask(c, reader, {"request_id": "1", "action": "ping"})

        self.assertTrue(response["success"])

    def test_simultaneous_clients_are_served_in_parallel(self):
        clients_count = 6
        connected = threading.Barrier(clients_count, timeout=5)
        results = []
        errors = []
        lock = threading.Lock()

        def client(number):
            try:
                with socket.create_connection(
                    ("127.0.0.1", self.port), timeout=5
                ) as connection:
                    with connection.makefile("r", encoding="utf-8") as reader:
                        # Все клиенты подключены одновременно и держат
                        # соединение открытым: если бы сервер обслуживал
                        # их по очереди, барьер не был бы пройден.
                        connected.wait()

                        for step in range(3):
                            request_id = f"{number}-{step}"
                            response = ask(
                                connection,
                                reader,
                                {"request_id": request_id, "action": "ping"},
                            )

                            with lock:
                                results.append(
                                    (request_id, response["request_id"])
                                )
            except Exception as error:  # noqa: BLE001
                with lock:
                    errors.append(repr(error))

        threads = [
            threading.Thread(target=client, args=(number,))
            for number in range(clients_count)
        ]

        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=15)

        self.assertEqual(errors, [])
        self.assertEqual(len(results), clients_count * 3)
        # Каждый клиент получил ответ именно на свои запросы.
        self.assertTrue(all(sent == received for sent, received in results))

    def test_server_keeps_working_after_client_drops_connection(self):
        socket.create_connection(("127.0.0.1", self.port), timeout=5).close()

        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as c:
            with c.makefile("r", encoding="utf-8") as reader:
                response = ask(c, reader, {"request_id": "2", "action": "ping"})

        self.assertTrue(response["success"])


if __name__ == "__main__":
    unittest.main()
