"""Контроллер управления бронированиями помещений."""

from datetime import datetime
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from client.network import (
    TCPClient,
    NetworkError,
    ServerResponseError,
)


class BookingWorker(QThread):
    """Выполняет один запрос к серверу в отдельном потоке."""

    succeeded = Signal(str, dict)
    failed = Signal(str, str)

    def __init__(
        self,
        operation: str,
        action: str,
        data: dict[str, Any],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self.operation = operation
        self.action = action
        self.data = data

    def run(self) -> None:
        try:
            with TCPClient() as client:
                result = client.send_request(
                    self.action,
                    self.data,
                )

            self.succeeded.emit(self.operation, result)

        except ServerResponseError as error:
            self.failed.emit(
                self.operation,
                error.message,
            )

        except NetworkError as error:
            self.failed.emit(
                self.operation,
                str(error),
            )

        except (ValueError, TypeError) as error:
            self.failed.emit(
                self.operation,
                str(error),
            )

        except Exception:
            self.failed.emit(
                self.operation,
                "Произошла непредвиденная ошибка при работе с бронированиями.",
            )


class BookingController(QObject):
    """Управляет созданием и получением бронирований."""

    request_succeeded = Signal(str, dict)
    request_failed = Signal(str, str)

    loading_changed = Signal(str, bool)

    def __init__(
        self,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        self._token: str | None = None

        self._workers: set[BookingWorker] = set()

        self.bookings: list[dict[str, Any]] = []
        self.room_schedule: list[dict[str, Any]] = []

    @property
    def is_loading(self) -> bool:
        """Показывает, выполняется ли хотя бы один запрос."""

        return bool(self._workers)

    def set_token(self, token: str | None) -> None:
        """Устанавливает токен текущего пользователя."""

        if token is not None and (
            not isinstance(token, str) or not token.strip()
        ):
            raise ValueError("Некорректный токен авторизации.")

        self._token = token.strip() if token else None

    def clear(self) -> None:
        """Очищает данные при выходе пользователя."""

        self._token = None
        self.bookings = []
        self.room_schedule = []

    @staticmethod
    def _validate_id(
        value: Any,
        field_name: str,
    ) -> int:
        """Проверяет положительный целочисленный идентификатор."""

        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ValueError(
                f"Поле {field_name} должно быть положительным числом."
            )

        return value

    @staticmethod
    def _format_datetime(
        value: datetime | str,
        field_name: str,
    ) -> str:
        """Преобразует дату в ISO 8601 с часовым поясом."""

        if isinstance(value, datetime):
            result = value

        elif isinstance(value, str):
            normalized_value = (
                value[:-1] + "+00:00"
                if value.endswith("Z")
                else value
            )

            try:
                result = datetime.fromisoformat(normalized_value)
            except ValueError as error:
                raise ValueError(
                    f"Некорректная дата и время: {field_name}."
                ) from error

        else:
            raise ValueError(
                f"Поле {field_name} должно содержать дату и время."
            )

        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError(
                f"Для поля {field_name} необходимо указать часовой пояс."
            )

        return result.isoformat()

    def _start_request(
        self,
        operation: str,
        action: str,
        data: dict[str, Any],
    ) -> bool:
        """Запускает сетевой запрос в отдельном потоке."""

        if not self._token:
            self.request_failed.emit(
                operation,
                "Необходимо авторизоваться для работы с бронированиями.",
            )
            return False

        request_data = {
            **data,
            "token": self._token,
        }

        worker = BookingWorker(
            operation=operation,
            action=action,
            data=request_data,
            parent=self,
        )

        self._workers.add(worker)

        worker.succeeded.connect(self._on_success)
        worker.failed.connect(self._on_error)

        worker.finished.connect(
            partial(self._on_finished, worker)
        )

        self.loading_changed.emit(operation, True)

        worker.start()

        return True

    def create_booking(
        self,
        room_id: int,
        start_time: datetime | str,
        end_time: datetime | str,
        purpose: str,
    ) -> bool:
        """Создаёт бронирование помещения."""

        try:
            room_id = self._validate_id(
                room_id,
                "room_id",
            )

            start_time = self._format_datetime(
                start_time,
                "start_time",
            )

            end_time = self._format_datetime(
                end_time,
                "end_time",
            )

            start = datetime.fromisoformat(start_time)
            end = datetime.fromisoformat(end_time)

            if end <= start:
                raise ValueError(
                    "Время окончания должно быть позже времени начала."
                )

            if not isinstance(purpose, str):
                raise ValueError(
                    "Цель бронирования должна быть текстом."
                )

            purpose = purpose.strip()

            if not purpose:
                raise ValueError(
                    "Укажите цель бронирования."
                )

            if len(purpose) > 500:
                raise ValueError(
                    "Цель бронирования не должна превышать 500 символов."
                )

        except ValueError as error:
            self.request_failed.emit(
                "create_booking",
                str(error),
            )
            return False

        return self._start_request(
            operation="create_booking",
            action="create_booking",
            data={
                "room_id": room_id,
                "start_time": start_time,
                "end_time": end_time,
                "purpose": purpose,
            },
        )

    def load_my_bookings(
        self,
        include_cancelled: bool = False,
    ) -> bool:
        """Загружает бронирования текущего пользователя."""

        if not isinstance(include_cancelled, bool):
            self.request_failed.emit(
                "my_bookings",
                "Некорректное значение параметра include_cancelled.",
            )
            return False

        return self._start_request(
            operation="my_bookings",
            action="my_bookings",
            data={
                "include_cancelled": include_cancelled,
            },
        )

    def cancel_booking(
        self,
        booking_id: int,
    ) -> bool:
        """Отменяет бронирование текущего пользователя."""

        try:
            booking_id = self._validate_id(
                booking_id,
                "booking_id",
            )

        except ValueError as error:
            self.request_failed.emit(
                "cancel_booking",
                str(error),
            )
            return False

        return self._start_request(
            operation="cancel_booking",
            action="cancel_booking",
            data={
                "booking_id": booking_id,
            },
        )

    def load_room_schedule(
        self,
        room_id: int,
        start_time: datetime | str,
        end_time: datetime | str,
        include_cancelled: bool = False,
    ) -> bool:
        """Загружает расписание выбранного помещения."""

        try:
            room_id = self._validate_id(
                room_id,
                "room_id",
            )

            start_time = self._format_datetime(
                start_time,
                "start_time",
            )

            end_time = self._format_datetime(
                end_time,
                "end_time",
            )

            start = datetime.fromisoformat(start_time)
            end = datetime.fromisoformat(end_time)

            if end <= start:
                raise ValueError(
                    "Конец периода должен быть позже его начала."
                )

            if not isinstance(include_cancelled, bool):
                raise ValueError(
                    "Некорректное значение include_cancelled."
                )

        except ValueError as error:
            self.request_failed.emit(
                "room_schedule",
                str(error),
            )
            return False

        return self._start_request(
            operation="room_schedule",
            action="room_schedule",
            data={
                "room_id": room_id,
                "start_time": start_time,
                "end_time": end_time,
                "include_cancelled": include_cancelled,
            },
        )

    def _on_success(
        self,
        operation: str,
        result: dict,
    ) -> None:
        """Обрабатывает успешный ответ сервера."""

        if operation == "my_bookings":
            bookings = result.get("bookings")

            if not isinstance(bookings, list):
                self.request_failed.emit(
                    operation,
                    "Сервер вернул некорректный список бронирований.",
                )
                return

            self.bookings = bookings

        elif operation == "room_schedule":
            bookings = result.get("bookings")

            if not isinstance(bookings, list):
                self.request_failed.emit(
                    operation,
                    "Сервер вернул некорректное расписание помещения.",
                )
                return

            self.room_schedule = bookings

        self.request_succeeded.emit(
            operation,
            result,
        )

    def _on_error(
        self,
        operation: str,
        message: str,
    ) -> None:
        """Передаёт ошибку интерфейсу."""

        self.request_failed.emit(
            operation,
            message,
        )

    def _on_finished(
        self,
        worker: BookingWorker,
    ) -> None:
        """Освобождает завершившийся поток."""

        self._workers.discard(worker)

        operation = worker.operation

        worker.deleteLater()

        self.loading_changed.emit(
            operation,
            False,
        )
