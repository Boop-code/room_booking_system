from datetime import datetime
from typing import Any

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from server.database.connection import get_connection


class RoomRepository:
    """Репозиторий для работы с помещениями."""

    def get_all(
        self,
        category_id: int | None = None,
        min_capacity: int | None = None,
        is_active: bool = True,
    ) -> list[dict[str, Any]]:
        """Возвращает помещения с учётом заданных фильтров."""

        conditions = ["r.is_active = %s"]
        parameters: list[Any] = [is_active]

        if category_id is not None:
            conditions.append("r.category_id = %s")
            parameters.append(category_id)

        if min_capacity is not None:
            conditions.append("r.capacity >= %s")
            parameters.append(min_capacity)

        where_clause = " AND ".join(conditions)

        query = f"""
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE {where_clause}
            ORDER BY c.name, r.room_number;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query, parameters)
                return [dict(row) for row in cursor.fetchall()]

    def get_available(
        self,
        start_time: datetime,
        end_time: datetime,
        category_id: int | None = None,
        min_capacity: int | None = None,
    ) -> list[dict[str, Any]]:
        """Возвращает свободные помещения на заданный интервал."""

        conditions = [
            "r.is_active = TRUE",
            """
            NOT EXISTS (
                SELECT 1
                FROM bookings AS b
                WHERE b.room_id = r.id
                    AND b.status = 'active'
                    AND b.start_time < %s
                    AND b.end_time > %s
            )
            """,
        ]

        parameters: list[Any] = [end_time, start_time]

        if category_id is not None:
            conditions.append("r.category_id = %s")
            parameters.append(category_id)

        if min_capacity is not None:
            conditions.append("r.capacity >= %s")
            parameters.append(min_capacity)

        where_clause = " AND ".join(conditions)

        query = f"""
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE {where_clause}
            ORDER BY c.name, r.room_number;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query, parameters)
                return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def _add_audit_entry(
        cursor: Any,
        user_id: int,
        action: str,
        details: dict[str, Any],
    ) -> None:
        """Добавляет запись аудита в текущую транзакцию."""

        cursor.execute(
            """
            INSERT INTO audit_log (
                user_id,
                action,
                details
            )
            VALUES (%s, %s, %s);
            """,
            (
                user_id,
                action,
                Jsonb(details),
            ),
        )

    def create(
        self,
        name: str,
        room_number: str,
        category_id: int,
        capacity: int,
        user_id: int,
        description: str | None = None,
    ) -> dict[str, Any] | None:
        """Создаёт помещение и записывает действие в аудит."""

        query = """
            INSERT INTO rooms (
                name,
                room_number,
                category_id,
                capacity,
                description
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
        """

        select_query = """
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active,
                r.created_at
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE r.id = %s;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    query,
                    (
                        name,
                        room_number,
                        category_id,
                        capacity,
                        description,
                    ),
                )

                row = cursor.fetchone()

                if row is None:
                    return None

                cursor.execute(
                    select_query,
                    (row["id"],),
                )

                result = cursor.fetchone()

                if result is None:
                    return None

                room = dict(result)

                self._add_audit_entry(
                    cursor=cursor,
                    user_id=user_id,
                    action="create_room",
                    details={
                        "room_id": room["id"],
                        "name": room["name"],
                        "room_number": room["room_number"],
                        "category_id": room["category_id"],
                        "capacity": room["capacity"],
                    },
                )

                return room

    def update(
        self,
        room_id: int,
        name: str,
        room_number: str,
        category_id: int,
        capacity: int,
        user_id: int,
        description: str | None = None,
    ) -> dict[str, Any] | None:
        """Изменяет помещение и записывает действие в аудит."""

        query = """
            UPDATE rooms
            SET
                name = %s,
                room_number = %s,
                category_id = %s,
                capacity = %s,
                description = %s
            WHERE id = %s
            RETURNING id;
        """

        select_query = """
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active,
                r.created_at
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE r.id = %s;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(
                    query,
                    (
                        name,
                        room_number,
                        category_id,
                        capacity,
                        description,
                        room_id,
                    ),
                )

                row = cursor.fetchone()

                if row is None:
                    return None

                cursor.execute(
                    select_query,
                    (room_id,),
                )

                result = cursor.fetchone()

                if result is None:
                    return None

                room = dict(result)

                self._add_audit_entry(
                    cursor=cursor,
                    user_id=user_id,
                    action="update_room",
                    details={
                        "room_id": room["id"],
                        "name": room["name"],
                        "room_number": room["room_number"],
                        "category_id": room["category_id"],
                        "capacity": room["capacity"],
                    },
                )

                return room

    def deactivate(
        self,
        room_id: int,
        user_id: int,
    ) -> dict[str, Any] | None:
        """Деактивирует помещение без физического удаления."""

        query = """
            UPDATE rooms
            SET is_active = FALSE
            WHERE id = %s
              AND is_active = TRUE
            RETURNING id;
        """

        select_query = """
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active,
                r.created_at
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE r.id = %s;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query, (room_id,))
                row = cursor.fetchone()

                if row is None:
                    return None

                cursor.execute(
                    select_query,
                    (room_id,),
                )

                result = cursor.fetchone()

                if result is None:
                    return None

                room = dict(result)

                self._add_audit_entry(
                    cursor=cursor,
                    user_id=user_id,
                    action="deactivate_room",
                    details={
                        "room_id": room["id"],
                        "name": room["name"],
                        "room_number": room["room_number"],
                    },
                )

                return room

    def activate(
        self,
        room_id: int,
        user_id: int,
    ) -> dict[str, Any] | None:
        """Возвращает деактивированное помещение в работу."""

        query = """
            UPDATE rooms
            SET is_active = TRUE
            WHERE id = %s
              AND is_active = FALSE
            RETURNING id;
        """

        select_query = """
            SELECT
                r.id,
                r.name,
                r.room_number,
                r.category_id,
                c.name AS category_name,
                r.capacity,
                r.description,
                r.is_active,
                r.created_at
            FROM rooms AS r
            JOIN categories AS c
                ON c.id = r.category_id
            WHERE r.id = %s;
        """

        with get_connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                cursor.execute(query, (room_id,))
                row = cursor.fetchone()

                if row is None:
                    return None

                cursor.execute(select_query, (room_id,))
                result = cursor.fetchone()

                if result is None:
                    return None

                room = dict(result)

                self._add_audit_entry(
                    cursor=cursor,
                    user_id=user_id,
                    action="activate_room",
                    details={
                        "room_id": room["id"],
                        "name": room["name"],
                        "room_number": room["room_number"],
                    },
                )

                return room
