"""TCP-клиент для взаимодействия с сервером системы бронирования."""

import json
import os
import socket
import threading
import uuid
from typing import Any


MAX_MESSAGE_SIZE = 1024 * 1024


class NetworkError(Exception):
    """Ошибка сетевого подключения или обмена данными."""


class ServerResponseError(Exception):
    """Сервер вернул ответ с ошибкой."""

    def __init__(
        self,
        message: str,
        code: str = "REQUEST_ERROR",
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class TCPClient:
    """Клиент для обмена JSON-сообщениями с TCP-сервером."""

    def __init__(
        self,
        host: str | None = None,
        port: int | None = None,
        timeout: float = 10.0,
    ) -> None:
        self.host = host or os.getenv("TCP_HOST", "127.0.0.1")
        self.port = port or int(os.getenv("TCP_PORT", "5050"))
        self.timeout = timeout

        self._socket: socket.socket | None = None
        self._receive_buffer = bytearray()
        self._lock = threading.Lock()

    @property
    def is_connected(self) -> bool:
        """Показывает, установлено ли TCP-соединение."""
        return self._socket is not None

    def connect(self) -> None:
        """Устанавливает соединение с сервером."""

        if self._socket is not None:
            return

        try:
            self._socket = socket.create_connection(
                (self.host, self.port),
                timeout=self.timeout,
            )
            self._socket.settimeout(self.timeout)
            self._receive_buffer.clear()

        except (OSError, socket.timeout) as error:
            self._socket = None
            raise NetworkError(
                f"Не удалось подключиться к серверу "
                f"{self.host}:{self.port}. Проверьте, запущен ли сервер."
            ) from error

    def disconnect(self) -> None:
        """Закрывает TCP-соединение."""

        if self._socket is not None:
            try:
                self._socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

            try:
                self._socket.close()
            except OSError:
                pass

            self._socket = None

        self._receive_buffer.clear()

    def _receive_message(self) -> dict[str, Any]:
        """Получает одно JSON-сообщение, заканчивающееся символом новой строки."""

        if self._socket is None:
            raise NetworkError("Нет подключения к серверу.")

        while True:
            newline_index = self._receive_buffer.find(b"\n")

            if newline_index != -1:
                message = bytes(
                    self._receive_buffer[:newline_index]
                )
                del self._receive_buffer[:newline_index + 1]
                break

            if len(self._receive_buffer) > MAX_MESSAGE_SIZE:
                raise NetworkError(
                    "Размер ответа сервера превышает допустимый предел."
                )

            try:
                chunk = self._socket.recv(4096)
            except socket.timeout as error:
                raise NetworkError(
                    "Сервер не ответил за отведённое время."
                ) from error
            except OSError as error:
                raise NetworkError(
                    "Ошибка при получении ответа от сервера."
                ) from error

            if not chunk:
                raise NetworkError(
                    "Сервер закрыл соединение."
                )

            self._receive_buffer.extend(chunk)

        if len(message) > MAX_MESSAGE_SIZE:
            raise NetworkError(
                "Размер ответа сервера превышает допустимый предел."
            )

        try:
            response = json.loads(message.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise NetworkError(
                "Сервер вернул некорректный JSON-ответ."
            ) from error

        if not isinstance(response, dict):
            raise NetworkError(
                "Ответ сервера должен быть JSON-объектом."
            )

        return response

    def send_request(
        self,
        action: str,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Отправляет запрос серверу и возвращает поле data из ответа.

        При ошибке сервера выбрасывает ServerResponseError.
        При сетевой ошибке выбрасывает NetworkError.
        """

        if not isinstance(action, str) or not action.strip():
            raise ValueError("Необходимо указать действие action.")

        if data is None:
            data = {}

        if not isinstance(data, dict):
            raise ValueError("Параметр data должен быть словарём.")

        request_id = uuid.uuid4().hex

        request = {
            "request_id": request_id,
            "action": action.strip(),
            "data": data,
        }

        try:
            message = (
                json.dumps(
                    request,
                    ensure_ascii=False,
                ) + "\n"
            ).encode("utf-8")
        except (TypeError, ValueError) as error:
            raise ValueError(
                "Не удалось преобразовать запрос в JSON."
            ) from error

        if len(message) > MAX_MESSAGE_SIZE:
            raise ValueError(
                "Размер запроса превышает допустимый предел."
            )

        with self._lock:
            try:
                if self._socket is None:
                    self.connect()

                if self._socket is None:
                    raise NetworkError(
                        "Не удалось установить соединение с сервером."
                    )

                self._socket.sendall(message)
                response = self._receive_message()

            except NetworkError:
                self.disconnect()
                raise

            except OSError as error:
                self.disconnect()
                raise NetworkError(
                    "Ошибка при отправке запроса серверу."
                ) from error

            success = response.get("success")

            if not isinstance(success, bool):
                self.disconnect()
                raise NetworkError(
                    "Ответ сервера не содержит корректного поля success."
                )

            if not success:
                error_data = response.get("error")

                if isinstance(error_data, dict):
                    error_message = error_data.get(
                        "message",
                        "Сервер отклонил запрос.",
                    )
                    error_code = error_data.get(
                        "code",
                        "REQUEST_ERROR",
                    )
                else:
                    error_message = "Сервер отклонил запрос."
                    error_code = "REQUEST_ERROR"

                raise ServerResponseError(
                    message=str(error_message),
                    code=str(error_code),
                )

            response_data = response.get("data", {})

            if not isinstance(response_data, dict):
                self.disconnect()
                raise NetworkError(
                    "Поле data в ответе сервера должно быть объектом."
                )

            return response_data

    def ping(self) -> dict[str, Any]:
        """Проверяет доступность сервера."""

        return self.send_request("ping")

    def health(self) -> dict[str, Any]:
        """Проверяет доступность сервера и базы данных."""

        return self.send_request("health")

    def __enter__(self) -> "TCPClient":
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_value: Any,
        traceback: Any,
    ) -> None:
        self.disconnect()