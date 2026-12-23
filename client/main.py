"""Точка входа PySide6-клиента."""

import sys

from PySide6.QtWidgets import (
    QApplication,
    QMessageBox,
)

from client.controllers import (
    AuthController,
    CatalogController,
)
from client.controllers.api_controller import ApiController
from client.controllers.booking_controller import BookingController
from client.views.login_window import LoginWindow
from client.views.main_window import MainWindow


class ClientApplication:
    """Управляет окнами и состоянием клиентского приложения."""

    def __init__(self) -> None:
        self.app = QApplication(sys.argv)
        self.app.setApplicationName(
            "Система бронирования помещений"
        )

        self.auth_controller = AuthController()
        self.catalog_controller = CatalogController()
        self.booking_controller = BookingController()
        self.api_controller = ApiController()

        self.login_window: LoginWindow | None = None
        self.main_window: MainWindow | None = None

        self._connect_controller()
        self._show_login_window()

    def _connect_controller(self) -> None:
        """Подключает сигналы контроллеров."""

        self.auth_controller.login_succeeded.connect(
            self._on_login_succeeded
        )
        self.auth_controller.login_failed.connect(
            self._on_login_failed
        )
        self.auth_controller.logout_succeeded.connect(
            self._on_logout_succeeded
        )
        self.auth_controller.logout_failed.connect(
            self._on_logout_failed
        )
        self.auth_controller.register_succeeded.connect(
            self._on_register_succeeded
        )
        self.auth_controller.register_failed.connect(
            self._on_register_failed
        )

        self.catalog_controller.catalog_loaded.connect(
            self._on_catalog_loaded
        )
        self.catalog_controller.catalog_failed.connect(
            self._on_catalog_failed
        )
        self.catalog_controller.loading_changed.connect(
            self._on_catalog_loading_changed
        )

        self.booking_controller.request_succeeded.connect(
            self._on_booking_succeeded
        )
        self.booking_controller.request_failed.connect(
            self._on_booking_failed
        )
        self.booking_controller.loading_changed.connect(
            self._on_booking_loading_changed
        )

        self.api_controller.request_succeeded.connect(
            self._on_api_succeeded
        )
        self.api_controller.request_failed.connect(
            self._on_api_failed
        )
        self.api_controller.loading_changed.connect(
            self._on_api_loading_changed
        )

    def _show_login_window(self) -> None:
        """Открывает окно авторизации."""

        self.login_window = LoginWindow()
        self.login_window.login_requested.connect(
            self.auth_controller.login
        )
        self.login_window.register_requested.connect(
            self.auth_controller.register
        )
        self.login_window.show()

    def _on_login_succeeded(self, user: dict) -> None:
        """Открывает главное окно после авторизации."""

        if self.login_window is not None:
            self.login_window.close()
            self.login_window.deleteLater()
            self.login_window = None

        token = self.auth_controller.token

        if not token:
            QMessageBox.critical(
                None,
                "Ошибка авторизации",
                "Не удалось получить токен пользовательской сессии.",
            )
            self._show_login_window()
            return

        self.booking_controller.set_token(token)
        self.api_controller.set_token(token)

        self.main_window = MainWindow(user)

        self.main_window.logout_requested.connect(
            self.auth_controller.logout
        )

        self.main_window.refresh_requested.connect(
            self.catalog_controller.load_catalog
        )

        self.main_window.create_booking_requested.connect(
            self.booking_controller.create_booking
        )

        self.main_window.room_schedule_requested.connect(
            self.booking_controller.load_room_schedule
        )

        self.main_window.bookings_refresh_requested.connect(
            self.booking_controller.load_my_bookings
        )

        self.main_window.cancel_booking_requested.connect(
            self.booking_controller.cancel_booking
        )

        self.main_window.search_page.search_requested.connect(
            self.api_controller.find_available_rooms
        )

        admin_page = self.main_window.admin_page

        if admin_page is not None:
            admin_page.statistics_requested.connect(
                self.api_controller.load_statistics
            )
            admin_page.audit_requested.connect(
                lambda: self.api_controller.load_audit_log()
            )
            admin_page.room_create_requested.connect(
                self.api_controller.create_room
            )
            admin_page.room_update_requested.connect(
                self.api_controller.update_room
            )
            admin_page.room_deactivate_requested.connect(
                self.api_controller.deactivate_room
            )
            admin_page.room_activate_requested.connect(
                self.api_controller.activate_room
            )
            admin_page.inactive_rooms_requested.connect(
                self.api_controller.load_inactive_rooms
            )

        self.main_window.show()

        self.catalog_controller.load_catalog()
        self.booking_controller.load_my_bookings()

    def _on_login_failed(self, message: str) -> None:
        """Показывает ошибку авторизации."""

        if self.login_window is not None:
            self.login_window.show_error(message)

    def _on_logout_succeeded(self) -> None:
        """Завершает пользовательскую сессию."""

        self.booking_controller.clear()
        self.api_controller.clear()

        if self.main_window is not None:
            self.main_window.close()
            self.main_window.deleteLater()
            self.main_window = None

        self._show_login_window()

    def _on_register_succeeded(self, message: str) -> None:
        """Сообщает окну входа об успешной регистрации."""

        if self.login_window is not None:
            self.login_window.on_register_succeeded(message)

    def _on_register_failed(self, message: str) -> None:
        """Показывает ошибку регистрации."""

        if self.login_window is not None:
            self.login_window.on_register_failed(message)

    def _on_logout_failed(self, message: str) -> None:
        """Показывает ошибку завершения сессии."""

        if self.main_window is not None:
            QMessageBox.warning(
                self.main_window,
                "Ошибка выхода",
                message,
            )

    def _on_catalog_loaded(
        self,
        categories_result: dict,
        rooms: list,
    ) -> None:
        """Передаёт загруженный каталог главному окну."""

        if self.main_window is not None:
            self.main_window.set_catalog(
                categories_result,
                rooms,
            )

    def _on_catalog_failed(self, message: str) -> None:
        """Показывает ошибку загрузки каталога."""

        if self.main_window is not None:
            self.main_window.set_error(message)

    def _on_catalog_loading_changed(
        self,
        is_loading: bool,
    ) -> None:
        """Обновляет состояние элементов загрузки каталога."""

        if self.main_window is not None:
            self.main_window.set_loading(is_loading)

    def _on_booking_succeeded(
        self,
        operation: str,
        result: dict,
    ) -> None:
        """Обрабатывает успешную операцию с бронированием."""

        if self.main_window is None:
            return

        self.main_window.handle_booking_success(
            operation,
            result,
        )

        if operation in ("create_booking", "cancel_booking"):
            include_cancelled = (
                self.main_window.bookings_page
                .show_cancelled_checkbox.isChecked()
            )

            self.booking_controller.load_my_bookings(
                include_cancelled
            )

    def _on_booking_failed(
        self,
        operation: str,
        message: str,
    ) -> None:
        """Передаёт ошибку бронирования главному окну."""

        if self.main_window is not None:
            self.main_window.set_booking_error(
                operation,
                message,
            )

    def _on_booking_loading_changed(
        self,
        operation: str,
        is_loading: bool,
    ) -> None:
        """Обновляет состояние элементов бронирования."""

        if self.main_window is not None:
            self.main_window.set_booking_loading(
                operation,
                is_loading,
            )

    def _on_api_succeeded(
        self,
        operation: str,
        result: dict,
    ) -> None:
        """Передаёт результат дополнительных операций страницам."""

        window = self.main_window

        if window is None:
            return

        admin_page = window.admin_page

        if operation == "find_available_rooms":
            window.search_page.set_results(result.get("rooms", []))

        elif operation == "get_statistics" and admin_page is not None:
            admin_page.set_statistics(result)

        elif operation == "get_audit_log" and admin_page is not None:
            admin_page.set_audit(result.get("entries", []))

        elif operation == "list_rooms" and admin_page is not None:
            admin_page.set_inactive_rooms(result.get("rooms", []))

        elif operation in (
            "create_room",
            "update_room",
            "deactivate_room",
            "activate_room",
        ):
            if admin_page is not None:
                admin_page.set_info(
                    str(result.get("message", "Операция выполнена."))
                )

            self.catalog_controller.load_catalog()
            self.api_controller.load_inactive_rooms()

    def _on_api_failed(
        self,
        operation: str,
        message: str,
    ) -> None:
        """Показывает ошибку дополнительных операций."""

        window = self.main_window

        if window is None:
            return

        if operation == "find_available_rooms":
            window.search_page.set_error(message)

        elif window.admin_page is not None:
            window.admin_page.set_error(message)

    def _on_api_loading_changed(
        self,
        operation: str,
        is_loading: bool,
    ) -> None:
        """Обновляет состояние кнопок во время запросов."""

        window = self.main_window

        if window is None:
            return

        if operation == "find_available_rooms":
            window.search_page.set_loading(is_loading)

        elif window.admin_page is not None:
            window.admin_page.set_loading(operation, is_loading)

    def run(self) -> int:
        """Запускает цикл обработки событий Qt."""

        return self.app.exec()


def main() -> int:
    application = ClientApplication()
    return application.run()


if __name__ == "__main__":
    sys.exit(main())
