"""Контроллер авторизации и управления пользовательской сессией."""

from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from client.network import (
    TCPClient,
    NetworkError,
    ServerResponseError,
)


class RequestWorker(QThread):
    """Выполняет сетевой запрос в отдельном потоке."""

    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(
        self,
        action: str,
        data: dict[str, Any] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self.action = action
        self.data = data or {}

    def run(self) -> None:
        """Отправляет запрос серверу."""

        try:
            with TCPClient() as client:
                result = client.send_request(
                    self.action,
                    self.data,
                )

            self.succeeded.emit(result)

        except ServerResponseError as error:
            self.failed.emit(error.message)

        except NetworkError as error:
            self.failed.emit(str(error))

        except Exception:
            self.failed.emit(
                "Произошла непредвиденная ошибка при обмене "
                "данными с сервером."
            )


class AuthController(QObject):
    """Управляет авторизацией и пользовательской сессией."""

    login_succeeded = Signal(dict)
    login_failed = Signal(str)

    logout_succeeded = Signal()
    logout_failed = Signal(str)

    register_succeeded = Signal(str)
    register_failed = Signal(str)

    def __init__(
        self,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self.token: str | None = None
        self.user: dict[str, Any] | None = None

        self._worker: RequestWorker | None = None
        self._request_type: str | None = None

    @property
    def is_authenticated(self) -> bool:
        """Проверяет наличие активной пользовательской сессии."""

        return self.token is not None and self.user is not None

    def login(
        self,
        username: str,
        password: str,
    ) -> None:
        """Запускает авторизацию пользователя."""

        if self._worker is not None:
            return

        username = username.strip()

        if not username or not password:
            self.login_failed.emit(
                "Введите логин и пароль."
            )
            return

        self._start_request(
            request_type="login",
            action="login",
            data={
                "username": username,
                "password": password,
            },
        )

    def register(
        self,
        username: str,
        password: str,
        full_name: str,
    ) -> None:
        """Запускает регистрацию нового пользователя."""

        if self._worker is not None:
            return

        username = username.strip()
        full_name = full_name.strip()

        if not username or not password or not full_name:
            self.register_failed.emit("Заполните все поля.")
            return

        self._start_request(
            request_type="register",
            action="register",
            data={
                "username": username,
                "password": password,
                "full_name": full_name,
            },
        )

    def logout(self) -> None:
        """Завершает пользовательскую сессию."""

        if self._worker is not None:
            return

        if not self.token:
            self._clear_session()
            self.logout_succeeded.emit()
            return

        self._start_request(
            request_type="logout",
            action="logout",
            data={
                "token": self.token,
            },
        )

    def _start_request(
        self,
        request_type: str,
        action: str,
        data: dict[str, Any],
    ) -> None:
        """Создаёт и запускает сетевой поток."""

        self._request_type = request_type

        worker = RequestWorker(
            action=action,
            data=data,
            parent=self,
        )

        self._worker = worker

        worker.succeeded.connect(self._handle_success)
        worker.failed.connect(self._handle_error)
        worker.finished.connect(self._handle_finished)

        worker.start()

    def _handle_success(
        self,
        result: dict[str, Any],
    ) -> None:
        """Обрабатывает успешный ответ сервера."""

        if self._request_type == "login":
            token = result.get("token")
            user = result.get("user")

            if (
                not isinstance(token, str)
                or not token
                or not isinstance(user, dict)
            ):
                self.login_failed.emit(
                    "Сервер вернул некорректные данные авторизации."
                )
                return

            required_fields = (
                "id",
                "username",
                "full_name",
                "role",
            )

            if not all(field in user for field in required_fields):
                self.login_failed.emit(
                    "В ответе сервера отсутствуют данные пользователя."
                )
                return

            self.token = token
            self.user = user

            self.login_succeeded.emit(user)

        elif self._request_type == "logout":
            self._clear_session()
            self.logout_succeeded.emit()

        elif self._request_type == "register":
            self.register_succeeded.emit(
                str(
                    result.get(
                        "message",
                        "Пользователь успешно зарегистрирован.",
                    )
                )
            )

    def _handle_error(self, message: str) -> None:
        """Обрабатывает ошибку сетевого запроса."""

        if self._request_type == "login":
            self.login_failed.emit(message)

        elif self._request_type == "logout":
            self.logout_failed.emit(message)

        elif self._request_type == "register":
            self.register_failed.emit(message)

    def _handle_finished(self) -> None:
        """Освобождает ссылку на завершившийся поток."""

        self._worker = None
        self._request_type = None

    def _clear_session(self) -> None:
        """Удаляет данные пользовательской сессии."""

        self.token = None
        self.user = None