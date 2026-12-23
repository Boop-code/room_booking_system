
from datetime import datetime, timezone
from typing import Any

from server.repositories.room_repository import RoomRepository


class RoomError(Exception):
    """Ошибка при создании, изменении или деактивации помещения."""


class RoomService:
    """Сервис получения, фильтрации и управления помещениями."""

    def __init__(
        self,
        repository: RoomRepository | None = None,
    ) -> None:
        self.repository = repository or RoomRepository()

    @staticmethod
    def _validate_positive_integer(
        value: Any,
        field_name: str,
    ) -> None:
        if (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value <= 0
        ):
            raise ValueError(
                f"Поле {field_name} должно быть "
                "положительным целым числом."
            )

    @staticmethod
    def _validate_room_data(
        name: Any,
        room_number: Any,
        category_id: Any,
        capacity: Any,
        description: Any,
    ) -> tuple[str, str, int, int, str | None]:
        if not isinstance(name, str) or not name.strip():
            raise ValueError(
                "Название помещения не должно быть пустым."
            )

        name = name.strip()

        if len(name) > 150:
            raise ValueError(
                "Название помещения не должно превышать 150 символов."
            )

        if (
            not isinstance(room_number, str)
            or not room_number.strip()
        ):
            raise ValueError(
                "Номер помещения не должен быть пустым."
            )

        room_number = room_number.strip()

        if len(room_number) > 30:
            raise ValueError(
                "Номер помещения не должен превышать 30 символов."
            )

        RoomService._validate_positive_integer(
            category_id,
            "category_id",
        )
        RoomService._validate_positive_integer(
            capacity,
            "capacity",
        )

        if description is not None:
            if not isinstance(description, str):
                raise ValueError(
                    "Описание помещения должно быть строкой."
                )

            description = description.strip() or None

        return (
            name,
            room_number,
            category_id,
            capacity,
            description,
        )

    @staticmethod
    def _validate_filters(
        category_id: Any,
        min_capacity: Any,
        is_active: Any,
    ) -> None:
        if category_id is not None:
            RoomService._validate_positive_integer(
                category_id,
                "category_id",
            )

        if min_capacity is not None:
            RoomService._validate_positive_integer(
                min_capacity,
                "min_capacity",
            )

        if not isinstance(is_active, bool):
            raise ValueError(
                "Параметр is_active должен иметь логическое значение."
            )

    @staticmethod
    def _validate_datetime(value: Any, field_name: str) -> None:
        if not isinstance(value, datetime):
            raise ValueError(
                f"Поле {field_name} должно содержать дату и время."
            )

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                f"Поле {field_name} должно содержать часовой пояс."
            )

    def get_rooms(
        self,
        category_id: int | None = None,
        min_capacity: int | None = None,
        is_active: bool = True,
    ) -> list[dict[str, Any]]:
        """Возвращает помещения с проверкой фильтров."""

        self._validate_filters(
            category_id,
            min_capacity,
            is_active,
        )

        return self.repository.get_all(
            category_id=category_id,
            min_capacity=min_capacity,
            is_active=is_active,
        )

    def find_available_rooms(
        self,
        start_time: datetime,
        end_time: datetime,
        category_id: int | None = None,
        min_capacity: int | None = None,
    ) -> list[dict[str, Any]]:
        """Ищет свободные помещения на заданный период."""

        self._validate_datetime(start_time, "start_time")
        self._validate_datetime(end_time, "end_time")

        if end_time <= start_time:
            raise ValueError(
                "Время окончания должно быть позже времени начала."
            )

        if start_time <= datetime.now(timezone.utc):
            raise ValueError(
                "Время начала поиска должно быть в будущем."
            )

        self._validate_filters(
            category_id,
            min_capacity,
            True,
        )

        return self.repository.get_available(
            start_time=start_time,
            end_time=end_time,
            category_id=category_id,
            min_capacity=min_capacity,
        )

    def create_room(
        self,
        name: Any,
        room_number: Any,
        category_id: Any,
        capacity: Any,
        user_id: Any,
        description: Any = None,
    ) -> dict[str, Any]:
        """Создаёт помещение от имени администратора."""

        self._validate_positive_integer(user_id, "user_id")

        (
            name,
            room_number,
            category_id,
            capacity,
            description,
        ) = self._validate_room_data(
            name,
            room_number,
            category_id,
            capacity,
            description,
        )

        return self.repository.create(
            name=name,
            room_number=room_number,
            category_id=category_id,
            capacity=capacity,
            user_id=user_id,
            description=description,
        )

    def update_room(
        self,
        room_id: Any,
        name: Any,
        room_number: Any,
        category_id: Any,
        capacity: Any,
        user_id: Any,
        description: Any = None,
    ) -> dict[str, Any]:
        """Изменяет данные существующего помещения."""

        self._validate_positive_integer(room_id, "room_id")
        self._validate_positive_integer(user_id, "user_id")

        (
            name,
            room_number,
            category_id,
            capacity,
            description,
        ) = self._validate_room_data(
            name,
            room_number,
            category_id,
            capacity,
            description,
        )

        room = self.repository.update(
            room_id=room_id,
            name=name,
            room_number=room_number,
            category_id=category_id,
            capacity=capacity,
            user_id=user_id,
            description=description,
        )

        if room is None:
            raise RoomError(
                "Помещение не найдено или больше не активно."
            )

        return room

    def deactivate_room(
        self,
        room_id: Any,
        user_id: Any,
    ) -> dict[str, Any]:
        """Деактивирует помещение без физического удаления."""

        self._validate_positive_integer(room_id, "room_id")
        self._validate_positive_integer(user_id, "user_id")

        room = self.repository.deactivate(
            room_id=room_id,
            user_id=user_id,
        )

        if room is None:
            raise RoomError(
                "Помещение не найдено или уже деактивировано."
            )

        return room

    def activate_room(
        self,
        room_id: Any,
        user_id: Any,
    ) -> dict[str, Any]:
        """Возвращает деактивированное помещение в работу."""

        self._validate_positive_integer(room_id, "room_id")
        self._validate_positive_integer(user_id, "user_id")

        room = self.repository.activate(
            room_id=room_id,
            user_id=user_id,
        )

        if room is None:
            raise RoomError(
                "Помещение не найдено или уже активно."
            )

        return room
