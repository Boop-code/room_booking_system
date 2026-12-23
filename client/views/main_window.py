"""Главное окно системы бронирования помещений."""

from datetime import datetime
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from client.views.admin_widget import AdminWidget
from client.views.booking_dialog import BookingDialog
from client.views.bookings_widget import BookingsWidget
from client.views.search_widget import SearchWidget


class RoomCard(QFrame):
    """Карточка отдельного помещения."""

    details_requested = Signal(dict)

    def __init__(
        self,
        room: dict[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.room = room
        self.setObjectName("room_card")
        self.setMinimumHeight(205)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self._build_interface()

    def _build_interface(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(9)

        name = QLabel(str(self.room.get("name", "Без названия")))
        name.setObjectName("room_name")
        name.setWordWrap(True)

        category = QLabel(
            str(self.room.get("category_name", "Без категории"))
        )
        category.setObjectName("room_category")

        number = QLabel(
            f"Номер помещения: {self.room.get('room_number', '—')}"
        )

        capacity = QLabel(
            f"Вместимость: {self.room.get('capacity', '—')} чел."
        )

        description = QLabel(
            str(self.room.get("description") or "Описание отсутствует.")
        )
        description.setObjectName("room_description")
        description.setWordWrap(True)
        description.setMaximumHeight(42)

        layout.addWidget(name)
        layout.addWidget(category)
        layout.addWidget(number)
        layout.addWidget(capacity)
        layout.addWidget(description)
        layout.addStretch()

        details_button = QPushButton("Подробнее")
        details_button.setObjectName("details_button")
        details_button.setCursor(Qt.CursorShape.PointingHandCursor)
        details_button.clicked.connect(
            lambda: self.details_requested.emit(self.room)
        )

        layout.addWidget(details_button)

        self.setStyleSheet(
            """
            QFrame#room_card {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
            }

            QFrame#room_card:hover {
                border: 1px solid #93b4e8;
            }

            QLabel#room_name {
                font-size: 16px;
                font-weight: bold;
                color: #1e3a5f;
            }

            QLabel#room_category {
                color: #2878e5;
                font-size: 12px;
                font-weight: bold;
            }

            QLabel#room_description {
                color: #64748b;
                font-size: 12px;
            }

            QPushButton#details_button {
                background-color: #eaf2ff;
                color: #1d65c5;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-weight: bold;
            }

            QPushButton#details_button:hover {
                background-color: #d7e7ff;
            }
            """
        )


class RoomDetailsDialog(QDialog):
    """Окно подробной информации о помещении."""

    booking_requested = Signal(int)

    def __init__(
        self,
        room: dict[str, Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.room = room
        self.setWindowTitle("Информация о помещении")
        self.setMinimumWidth(430)
        self.setMaximumWidth(520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(13)

        title = QLabel(str(room.get("name", "Помещение")))
        title.setStyleSheet(
            """
            font-size: 21px;
            font-weight: bold;
            color: #1e3a5f;
            """
        )
        title.setWordWrap(True)
        layout.addWidget(title)

        fields = [
            ("Номер помещения", room.get("room_number", "—")),
            ("Категория", room.get("category_name", "—")),
            ("Вместимость", f"{room.get('capacity', '—')} человек"),
            (
                "Описание",
                room.get("description") or "Описание отсутствует.",
            ),
            (
                "Статус",
                "Активно" if room.get("is_active") else "Неактивно",
            ),
        ]

        for field_name, value in fields:
            field_label = QLabel(str(field_name))
            field_label.setStyleSheet(
                "font-weight: bold; color: #475569;"
            )

            value_label = QLabel(str(value))
            value_label.setWordWrap(True)
            value_label.setStyleSheet(
                "color: #64748b; font-size: 14px;"
            )

            layout.addWidget(field_label)
            layout.addWidget(value_label)

        if room.get("is_active"):
            booking_button = QPushButton("Забронировать помещение")
            booking_button.clicked.connect(self._request_booking)
            layout.addWidget(booking_button)

        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)

    def _request_booking(self) -> None:
        room_id = self.room.get("id")

        if isinstance(room_id, int):
            self.booking_requested.emit(room_id)
            self.accept()


class MainWindow(QMainWindow):
    """Главное окно системы бронирования помещений."""

    logout_requested = Signal()

    refresh_requested = Signal()

    create_booking_requested = Signal(int, object, object, str)
    room_schedule_requested = Signal(int, object, object)
    bookings_refresh_requested = Signal(bool)
    cancel_booking_requested = Signal(int)

    def __init__(
        self,
        user: dict[str, Any],
    ) -> None:
        super().__init__()

        self.user = user
        self.is_admin = user.get("role") == "admin"

        self.categories: list[dict[str, Any]] = []
        self.rooms: list[dict[str, Any]] = []

        self.booking_dialog: BookingDialog | None = None

        self.setWindowTitle("Система бронирования помещений")
        self.resize(1150, 760)
        self.setMinimumSize(850, 600)

        self._build_interface()
        self._connect_signals()

    def _build_interface(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow {
                background-color: #f3f6fb;
            }

            QWidget {
                font-family: "Segoe UI";
                color: #1f2937;
            }

            QFrame#header {
                background-color: white;
                border-bottom: 1px solid #e2e8f0;
            }

            QLabel#app_title {
                font-size: 20px;
                font-weight: bold;
                color: #1e3a5f;
            }

            QLabel#user_name {
                font-size: 14px;
                font-weight: bold;
            }

            QLabel#user_role {
                color: #64748b;
                font-size: 12px;
            }

            QFrame#content {
                background-color: white;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }

            QLabel#section_title {
                font-size: 23px;
                font-weight: bold;
                color: #1e3a5f;
            }

            QLabel#section_description {
                color: #64748b;
                font-size: 13px;
            }

            QLineEdit, QComboBox {
                background-color: white;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 9px;
                min-height: 20px;
            }

            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #2878e5;
            }

            QPushButton#logout_button {
                background-color: #fee2e2;
                color: #b91c1c;
                border: none;
                border-radius: 6px;
                padding: 9px 16px;
                font-weight: bold;
            }

            QPushButton#logout_button:hover {
                background-color: #fecaca;
            }

            QPushButton#refresh_button,
            QPushButton#navigation_button {
                background-color: #eaf2ff;
                color: #1d65c5;
                border: none;
                border-radius: 6px;
                padding: 9px 14px;
                font-weight: bold;
            }

            QPushButton#refresh_button:hover,
            QPushButton#navigation_button:hover {
                background-color: #d7e7ff;
            }

            QPushButton#navigation_button:checked {
                background-color: #2878e5;
                color: white;
            }

            QLabel#status_label {
                color: #64748b;
                padding: 10px;
            }

            QScrollArea {
                border: none;
                background: transparent;
            }
            """
        )

        central = QWidget()
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self._build_header(root_layout)
        self._build_navigation(root_layout)

        self.pages = QStackedWidget()

        self.catalog_page = self._build_catalog_page()
        self.bookings_page = BookingsWidget()
        self.search_page = SearchWidget()
        self.admin_page: AdminWidget | None = None

        self.pages.addWidget(self.catalog_page)
        self.pages.addWidget(self.bookings_page)
        self.pages.addWidget(self.search_page)

        if self.is_admin:
            self.admin_page = AdminWidget()
            self.pages.addWidget(self.admin_page)

        root_layout.addWidget(self.pages, 1)
        root_layout.setContentsMargins(25, 0, 25, 20)

    def _build_header(self, root_layout: QVBoxLayout) -> None:
        header = QFrame()
        header.setObjectName("header")

        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(25, 15, 25, 15)

        title = QLabel("Бронирование помещений")
        title.setObjectName("app_title")

        header_layout.addWidget(title)
        header_layout.addStretch()

        user_layout = QVBoxLayout()
        user_layout.setSpacing(2)

        full_name = self.user.get(
            "full_name",
            self.user.get("username", "Пользователь"),
        )

        role = self.user.get("role", "user")
        role_name = (
            "Администратор"
            if role == "admin"
            else "Пользователь"
        )

        user_name_label = QLabel(str(full_name))
        user_name_label.setObjectName("user_name")

        user_role_label = QLabel(role_name)
        user_role_label.setObjectName("user_role")

        user_layout.addWidget(user_name_label)
        user_layout.addWidget(user_role_label)

        header_layout.addLayout(user_layout)

        logout_button = QPushButton("Выйти")
        logout_button.setObjectName("logout_button")
        logout_button.clicked.connect(self.logout_requested.emit)

        header_layout.addWidget(logout_button)
        root_layout.addWidget(header)

    def _build_navigation(self, root_layout: QVBoxLayout) -> None:
        navigation = QHBoxLayout()
        navigation.setContentsMargins(0, 15, 0, 15)
        navigation.setSpacing(10)

        self.catalog_navigation_button = QPushButton("Каталог помещений")
        self.catalog_navigation_button.setObjectName("navigation_button")
        self.catalog_navigation_button.setCheckable(True)
        self.catalog_navigation_button.setChecked(True)

        self.bookings_navigation_button = QPushButton("Мои бронирования")
        self.bookings_navigation_button.setObjectName("navigation_button")
        self.bookings_navigation_button.setCheckable(True)

        self.search_navigation_button = QPushButton("Поиск свободных")
        self.search_navigation_button.setObjectName("navigation_button")
        self.search_navigation_button.setCheckable(True)

        self.admin_navigation_button: QPushButton | None = None

        if self.is_admin:
            self.admin_navigation_button = QPushButton("Администрирование")
            self.admin_navigation_button.setObjectName("navigation_button")
            self.admin_navigation_button.setCheckable(True)

        self.new_booking_button = QPushButton("Новое бронирование")
        self.new_booking_button.setObjectName("navigation_button")

        navigation.addWidget(self.catalog_navigation_button)
        navigation.addWidget(self.search_navigation_button)
        navigation.addWidget(self.bookings_navigation_button)

        if self.admin_navigation_button is not None:
            navigation.addWidget(self.admin_navigation_button)

        navigation.addWidget(self.new_booking_button)
        navigation.addStretch()

        root_layout.addLayout(navigation)

    def _build_catalog_page(self) -> QWidget:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)

        content = QFrame()
        content.setObjectName("content")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(25, 25, 25, 25)
        content_layout.setSpacing(15)

        heading = QLabel("Каталог помещений")
        heading.setObjectName("section_title")

        description = QLabel(
            "Просматривайте доступные помещения и информацию о них."
        )
        description.setObjectName("section_description")

        content_layout.addWidget(heading)
        content_layout.addWidget(description)

        filters_layout = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Поиск по названию или номеру..."
        )

        self.category_combo = QComboBox()
        self.category_combo.setMinimumWidth(220)
        self.category_combo.addItem("Все категории", None)

        self.refresh_button = QPushButton("Обновить")
        self.refresh_button.setObjectName("refresh_button")

        filters_layout.addWidget(self.search_input, 1)
        filters_layout.addWidget(self.category_combo)
        filters_layout.addWidget(self.refresh_button)

        content_layout.addLayout(filters_layout)

        self.status_label = QLabel("Загрузка каталога...")
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        content_layout.addWidget(self.status_label)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.rooms_container = QWidget()
        self.rooms_layout = QGridLayout(self.rooms_container)
        self.rooms_layout.setContentsMargins(5, 5, 5, 5)
        self.rooms_layout.setHorizontalSpacing(15)
        self.rooms_layout.setVerticalSpacing(15)
        self.rooms_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area.setWidget(self.rooms_container)
        content_layout.addWidget(self.scroll_area, 1)

        page_layout.addWidget(content, 1)

        return page

    def _connect_signals(self) -> None:
        self.search_input.textChanged.connect(self._apply_filters)
        self.category_combo.currentIndexChanged.connect(
            self._apply_filters
        )

        self.refresh_button.clicked.connect(self.refresh_requested.emit)

        self.catalog_navigation_button.clicked.connect(
            self.show_catalog_page
        )
        self.bookings_navigation_button.clicked.connect(
            self.show_bookings_page
        )
        self.search_navigation_button.clicked.connect(
            self.show_search_page
        )
        if self.admin_navigation_button is not None:
            self.admin_navigation_button.clicked.connect(
                self.show_admin_page
            )
        self.new_booking_button.clicked.connect(
            lambda: self.show_booking_dialog()
        )
        self.search_page.book_requested.connect(
            lambda room_id, start, end: self.show_booking_dialog(
                room_id, start, end
            )
        )

        self.bookings_page.refresh_requested.connect(
            self.bookings_refresh_requested.emit
        )
        self.bookings_page.cancel_requested.connect(
            self.cancel_booking_requested.emit
        )

    def _show_page(
        self,
        page: QWidget,
        active_button: QPushButton | None,
    ) -> None:
        """Переключает страницу и подсвечивает кнопку навигации."""

        self.pages.setCurrentWidget(page)

        for button in (
            self.catalog_navigation_button,
            self.search_navigation_button,
            self.bookings_navigation_button,
            self.admin_navigation_button,
        ):
            if button is not None:
                button.setChecked(button is active_button)

    def show_catalog_page(self) -> None:
        self._show_page(
            self.catalog_page,
            self.catalog_navigation_button,
        )

    def show_search_page(self) -> None:
        self._show_page(
            self.search_page,
            self.search_navigation_button,
        )

    def show_admin_page(self) -> None:
        if self.admin_page is None:
            return

        self._show_page(
            self.admin_page,
            self.admin_navigation_button,
        )
        self.admin_page.request_initial_data()

    def show_bookings_page(self) -> None:
        self._show_page(
            self.bookings_page,
            self.bookings_navigation_button,
        )

        self.bookings_refresh_requested.emit(
            self.bookings_page.show_cancelled_checkbox.isChecked()
        )

    def show_booking_dialog(
        self,
        selected_room_id: int | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> None:
        active_rooms = [
            room for room in self.rooms
            if room.get("is_active", False)
        ]

        if not active_rooms:
            QMessageBox.warning(
                self,
                "Нет помещений",
                "Сейчас нет доступных для бронирования помещений.",
            )
            return

        dialog = BookingDialog(active_rooms, self)

        if selected_room_id is not None:
            index = dialog.room_combo.findData(selected_room_id)
            if index >= 0:
                dialog.room_combo.setCurrentIndex(index)

        if start is not None and end is not None:
            dialog.set_period(start, end)

        dialog.create_requested.connect(
            self.create_booking_requested.emit
        )
        dialog.schedule_requested.connect(
            self.room_schedule_requested.emit
        )

        self.booking_dialog = dialog
        dialog.exec()
        self.booking_dialog = None

    def set_catalog(
        self,
        categories_result: dict[str, Any],
        rooms: list[dict[str, Any]],
    ) -> None:
        categories = categories_result.get("categories", [])

        self.categories = categories
        self.rooms = rooms

        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        self.category_combo.addItem("Все категории", None)

        for category in categories:
            self.category_combo.addItem(
                str(category.get("name", "Без названия")),
                category.get("id"),
            )

        self.category_combo.blockSignals(False)
        self._apply_filters()

        self.search_page.set_categories(categories)

        if self.admin_page is not None:
            self.admin_page.set_catalog(categories, rooms)

    def set_loading(self, is_loading: bool) -> None:
        self.refresh_button.setEnabled(not is_loading)

        if is_loading:
            self.status_label.setText("Загрузка каталога помещений...")
            self.status_label.show()

    def set_error(self, message: str) -> None:
        self.status_label.setText(
            f"Не удалось загрузить каталог.\n{message}"
        )
        self.status_label.show()

    def _apply_filters(self) -> None:
        search_text = self.search_input.text().strip().lower()
        selected_category = self.category_combo.currentData()

        filtered_rooms = []

        for room in self.rooms:
            if (
                selected_category is not None
                and room.get("category_id") != selected_category
            ):
                continue

            searchable_text = " ".join(
                [
                    str(room.get("name", "")),
                    str(room.get("room_number", "")),
                    str(room.get("category_name", "")),
                    str(room.get("description", "")),
                ]
            ).lower()

            if search_text and search_text not in searchable_text:
                continue

            filtered_rooms.append(room)

        self._render_rooms(filtered_rooms)

    def _render_rooms(
        self,
        rooms: list[dict[str, Any]],
    ) -> None:
        while self.rooms_layout.count():
            item = self.rooms_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        if not rooms:
            self.status_label.setText(
                "По заданным условиям помещения не найдены."
            )
            self.status_label.show()
            return

        self.status_label.setText(
            f"Найдено помещений: {len(rooms)}"
        )
        self.status_label.show()

        columns = 3

        for index, room in enumerate(rooms):
            card = RoomCard(room)
            card.details_requested.connect(self._show_room_details)

            row = index // columns
            column = index % columns

            self.rooms_layout.addWidget(card, row, column)

        for column in range(columns):
            self.rooms_layout.setColumnStretch(column, 1)

    def _show_room_details(
        self,
        room: dict[str, Any],
    ) -> None:
        dialog = RoomDetailsDialog(room, self)
        dialog.booking_requested.connect(self.show_booking_dialog)
        dialog.exec()

    def set_bookings(self, bookings: list[dict]) -> None:
        self.bookings_page.set_bookings(bookings)

    def set_booking_loading(
        self,
        operation: str,
        loading: bool,
    ) -> None:
        if operation in ("my_bookings", "cancel_booking"):
            self.bookings_page.set_loading(loading)

        if operation == "cancel_booking":
            self.bookings_page.set_cancel_loading(loading)

        if self.booking_dialog is not None:
            if operation in ("create_booking", "room_schedule"):
                self.booking_dialog.set_loading(loading)

    def set_booking_error(
        self,
        operation: str,
        message: str,
    ) -> None:
        if operation in ("my_bookings", "cancel_booking"):
            self.bookings_page.set_error(message)

        if self.booking_dialog is not None:
            if operation in ("create_booking", "room_schedule"):
                self.booking_dialog.show_error(message)

        if operation == "cancel_booking":
            self.bookings_page.show_message(message)

    def handle_booking_success(
        self,
        operation: str,
        result: dict,
    ) -> None:
        message = str(
            result.get("message", "Операция выполнена успешно.")
        )

        if operation == "my_bookings":
            bookings = result.get("bookings", [])
            self.set_bookings(bookings)

        elif operation == "room_schedule":
            if self.booking_dialog is not None:
                self.booking_dialog.show_schedule(
                    result.get("bookings", [])
                )

        elif operation == "create_booking":
            if self.booking_dialog is not None:
                self.booking_dialog.show_success(message)
                QMessageBox.information(
                    self.booking_dialog,
                    "Бронирование создано",
                    message,
                )
                self.booking_dialog.accept()

        elif operation == "cancel_booking":
            self.bookings_page.show_message(message)
