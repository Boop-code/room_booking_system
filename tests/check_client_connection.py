"""Проверка сетевого клиента приложения."""

from client.network import (
    TCPClient,
    NetworkError,
    ServerResponseError,
)


def main() -> None:
    print("Проверка TCP-клиента")
    print("-" * 50)

    try:
        with TCPClient() as client:
            print("\n1. Проверка ping")
            ping_result = client.ping()

            assert ping_result.get("status") == "pong"

            print("[OK] Сервер отвечает на ping")

            print("\n2. Проверка состояния сервера и БД")
            health_result = client.health()

            assert health_result.get("status") == "ok"

            print("[OK] Сервер и база данных доступны")
            print(
                f"База данных: {health_result.get('database')}"
            )

            print("\n3. Получение категорий")
            categories_result = client.send_request(
                "list_categories"
            )

            categories = categories_result.get(
                "categories",
                [],
            )

            assert isinstance(categories, list)

            print(
                f"[OK] Получено категорий: {len(categories)}"
            )

            for category in categories:
                print(
                    f"  - {category.get('name', 'Без названия')}"
                )

            print("\n4. Получение списка помещений")
            rooms_result = client.send_request(
                "list_rooms",
                {"is_active": True},
            )

            rooms = rooms_result.get("rooms", [])

            assert isinstance(rooms, list)

            print(
                f"[OK] Получено помещений: {len(rooms)}"
            )

            for room in rooms:
                print(
                    f"  - {room.get('name', 'Без названия')} "
                    f"(№ {room.get('room_number', '?')})"
                )

            print("\n" + "-" * 50)
            print("Все проверки TCP-клиента пройдены!")

    except NetworkError as error:
        print(f"\n[ОШИБКА СЕТИ] {error}")
        raise SystemExit(1)

    except ServerResponseError as error:
        print(
            f"\n[ОШИБКА СЕРВЕРА] "
            f"{error.code}: {error.message}"
        )
        raise SystemExit(1)

    except AssertionError:
        print("\n[ОШИБКА] Получен неожиданный ответ сервера.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()