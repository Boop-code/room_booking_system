
"""Получение нового токена администратора для проверочных скриптов."""

from getpass import getpass
from pathlib import Path

from client.network import (
    TCPClient,
    NetworkError,
    ServerResponseError,
)


TOKEN_FILE = (
    Path(__file__).resolve().parent.parent / "admin_token.txt"
)


def main() -> int:
    """Авторизует администратора и сохраняет его токен."""

    print("Обновление токена администратора")
    print("-" * 45)

    username = input("Логин администратора: ").strip()
    password = getpass("Пароль администратора: ")

    if not username or not password:
        print("\nОшибка: необходимо указать логин и пароль.")
        return 1

    try:
        with TCPClient() as client:
            result = client.send_request(
                "login",
                {
                    "username": username,
                    "password": password,
                },
            )

            token = result.get("token")
            user = result.get("user")

            if not isinstance(token, str) or not token:
                print("\nОшибка: сервер не вернул токен сессии.")
                return 1

            if not isinstance(user, dict):
                print("\nОшибка: сервер не вернул данные пользователя.")
                return 1

            if user.get("role") != "admin":
                try:
                    client.send_request(
                        "logout",
                        {"token": token},
                    )
                except (NetworkError, ServerResponseError):
                    pass

                print(
                    "\nОшибка: указанная учётная запись "
                    "не является администраторской."
                )
                return 1

            try:
                TOKEN_FILE.write_text(
                    token + "\n",
                    encoding="utf-8",
                )
            except OSError:
                try:
                    client.send_request(
                        "logout",
                        {"token": token},
                    )
                except (NetworkError, ServerResponseError):
                    pass

                raise

        print("\nТокен администратора успешно обновлён.")
        print(f"Файл: {TOKEN_FILE}")
        print("Сам токен не отображается.")

        return 0

    except ServerResponseError as error:
        print(
            f"\nОшибка авторизации: {error.message} "
            f"({error.code})"
        )
        return 1

    except NetworkError as error:
        print(f"\nОшибка подключения к серверу: {error}")
        return 1

    except OSError as error:
        print(f"\nНе удалось сохранить файл токена: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
