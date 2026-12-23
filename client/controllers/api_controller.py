"""Контроллер дополнительных операций: поиск свободных помещений,
статистика, журнал действий и администрирование помещений."""

from datetime import datetime
from functools import partial
from typing import Any

from PySide6.QtCore import QObject, Signal

from client.controllers.booking_controller import BookingWorker


def _to_iso(value: datetime | str, field_name: str) -> str:
    """Преобразует дату в ISO 8601 и проверяет наличие часового пояса."""

    if isinstance(value, str):
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value

        try:
            value = datetime.fromisoformat(normalized)
        except ValueError as error:
            raise ValueError(
                f"Некорректная дата и время: {field_name}."
            ) from error

    if not isinstance(value, datetime):
        raise ValueError(
            f"Поле {field_name} должно содержать дату и время."
        )

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            f"Для поля {field_name} необходимо указать часовой пояс."
        )

    return value.isoformat()


def _validate_period(
    start_time: datetime | str,
    end_time: datetime | str,
) -> tuple[str, str]:
    """Проверяет период и возвращает его границы в формате ISO 8601."""

    start = _to_iso(start_time, "start_time")
    end = _to_iso(end_time, "end_time")

    if datetime.fromisoformat(end) <= datetime.fromisoformat(start):
        raise ValueError(
            "Время окончания должно быть позже времени начала."
        )

    return start, end


class ApiController(QObject):
    """Выполняет запросы к серверу и сообщает о результате сигналами.

    Операции:
        find_available_rooms, get_statistics, get_audit_log,
        create_room, update_room, deactivate_room, activate_room,
        list_rooms (неактивные помещения).
    """

    request_succeeded = Signal(str, dict)
    request_failed = Signal(str, str)
    loading_changed = Signal(str, bool)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        self._token: str | None = None
        self._workers: set[BookingWorker] = set()

    def set_token(self, token: str | None) -> None:
        """Устанавливает токен текущего пользователя."""

        self._token = token.strip() if token else None

    def clear(self) -> None:
        """Сбрасывает состояние при выходе пользователя."""

        self._token = None

    def _start_request(
        self,
        operation: str,
        data: dict[str, Any],
    ) -> bool:
        """Запускает запрос в отдельном потоке (имя действия = операции)."""

        if not self._token:
            self.request_failed.emit(
                operation,
                "Необходимо авторизоваться.",
            )
            return False

        worker = BookingWorker(
            operation=operation,
            action=operation,
            data={**data, "token": self._token},
            parent=self,
        )

        self._workers.add(worker)

        worker.succeeded.connect(self.request_succeeded.emit)
        worker.failed.connect(self.request_failed.emit)
        worker.finished.connect(partial(self._on_finished, worker))

        self.loading_changed.emit(operation, True)
        worker.start()

        return True

    def _on_finished(self, worker: BookingWorker) -> None:
        self._workers.discard(worker)

        operation = worker.operation
        worker.deleteLater()

        self.loading_changed.emit(operation, False)

    def _fail(self, operation: str, error: ValueError) -> bool:
        self.request_failed.emit(operation, str(error))
        return False

    # Поиск свободных помещений.

    def find_available_rooms(
        self,
        start_time: datetime | str,
        end_time: datetime | str,
        category_id: int | None = None,
        min_capacity: int | None = None,
    ) -> bool:
        """Ищет помещения, свободные на весь указанный интервал."""

        operation = "find_available_rooms"

        try:
            start, end = _validate_period(start_time, end_time)

            if min_capacity is not None and (
                isinstance(min_capacity, bool)
                or not isinstance(min_capacity, int)
                or min_capacity <= 0
            ):
                raise ValueError(
                    "Вместимость должна быть положительным числом."
                )

        except ValueError as error:
            return self._fail(operation, error)

        data: dict[str, Any] = {"start_time": start, "end_time": end}

        if category_id is not None:
            data["category_id"] = category_id

        if min_capacity is not None:
            data["min_capacity"] = min_capacity

        return self._start_request(operation, data)

    # Статистика и журнал (только администратор).

    def load_statistics(
        self,
        start_time: datetime | str,
        end_time: datetime | str,
    ) -> bool:
        """Загружает статистику загрузки помещений за период."""

        operation = "get_statistics"

        try:
            start, end = _validate_period(start_time, end_time)
        except ValueError as error:
            return self._fail(operation, error)

        return self._start_request(
            operation,
            {"start_time": start, "end_time": end},
        )

    def load_audit_log(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> bool:
        """Загружает последние записи журнала действий."""

        return self._start_request(
            "get_audit_log",
            {"limit": limit, "offset": offset},
        )

    # Администрирование помещений.

    def create_room(
        self,
        name: str,
        room_number: str,
        category_id: int,
        capacity: int,
        description: str | None = None,
    ) -> bool:
        """Создаёт помещение."""

        return self._start_request(
            "create_room",
            {
                "name": name,
                "room_number": room_number,
                "category_id": category_id,
                "capacity": capacity,
                "description": description,
            },
        )

    def update_room(
        self,
        room_id: int,
        name: str,
        room_number: str,
        category_id: int,
        capacity: int,
        description: str | None = None,
    ) -> bool:
        """Изменяет данные помещения."""

        return self._start_request(
            "update_room",
            {
                "room_id": room_id,
                "name": name,
                "room_number": room_number,
                "category_id": category_id,
                "capacity": capacity,
                "description": description,
            },
        )

    def deactivate_room(self, room_id: int) -> bool:
        """Деактивирует помещение."""

        return self._start_request(
            "deactivate_room",
            {"room_id": room_id},
        )

    def activate_room(self, room_id: int) -> bool:
        """Возвращает деактивированное помещение в работу."""

        return self._start_request(
            "activate_room",
            {"room_id": room_id},
        )

    def load_inactive_rooms(self) -> bool:
        """Загружает список деактивированных помещений."""

        return self._start_request(
            "list_rooms",
            {"is_active": False},
        )
