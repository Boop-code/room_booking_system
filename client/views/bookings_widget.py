"""Виджет просмотра и управления собственными бронированиями."""

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class BookingCard(QFrame):
    """Карточка отдельного бронирования."""

    cancel_requested = Signal(int)

    def __init__(
        self,
        booking: dict,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.booking = booking
        self.booking_id = booking.get("id")

        self.is_completed = self._is_completed(
            booking.get("end_time")
        )

        self.setObjectName("booking_card")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        self.setStyleSheet(
            """
            QFrame#booking_card {
                border: 1px solid #d5dce5;
                border-radius: 9px;
                background-color: white;
            }

            QLabel#booking_title {
                color: #1e3a5f;
                font-size: 16px;
                font-weight: bold;
            }

            QLabel#booking_status {
                font-weight: bold;
            }

            QPushButton#cancel_button {
                background-color: #fee2e2;
                color: #b91c1c;
                border: none;
                border-radius: 6px;
                padding: 8px;
                font-weight: bold;
            }

            QPushButton#cancel_button:hover {
                background-color: #fecaca;
            }

            QPushButton#cancel_button:disabled {
                background-color: #e5e7eb;
                color: #9ca3af;
            }
            """
        )

        self._setup_ui()

    @staticmethod
    def _parse_datetime(value: str | datetime | None) -> datetime | None:
        """Преобразует значение в дату с локальным часовым поясом."""

        try:
            if isinstance(value, datetime):
                date = value
            elif isinstance(value, str):
                date = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )
            else:
                return None

            return date.astimezone()

        except (ValueError, TypeError, AttributeError, OverflowError):
            return None

    @classmethod
    def _is_completed(cls, end_time: str | datetime | None) -> bool:
        """Проверяет, закончилось ли время бронирования."""

        end = cls._parse_datetime(end_time)

        if end is None:
            return False

        now = datetime.now().astimezone()

        return end <= now

    @classmethod
    def _format_datetime(cls, value: str | datetime | None) -> str:
        """Преобразует дату в удобный формат."""

        date = cls._parse_datetime(value)

        if date is None:
            return str(value or "Не указано")

        return date.strftime("%d.%m.%Y %H:%M")

    def _setup_ui(self) -> None:
        """Создаёт содержимое карточки."""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)

        room_name = self.booking.get(
            "room_name",
            "Помещение",
        )

        room_number = self.booking.get(
            "room_number",
            "",
        )

        title = QLabel(
            f"{room_name} ({room_number})"
        )
        title.setObjectName("booking_title")
        title.setWordWrap(True)

        layout.addWidget(title)

        start = self._format_datetime(
            self.booking.get("start_time")
        )

        end = self._format_datetime(
            self.booking.get("end_time")
        )

        layout.addWidget(
            QLabel(f"Начало: {start}")
        )

        layout.addWidget(
            QLabel(f"Окончание: {end}")
        )

        category = self.booking.get(
            "category_name",
            "",
        )

        if category:
            layout.addWidget(
                QLabel(f"Категория: {category}")
            )

        purpose = self.booking.get(
            "purpose",
            "",
        )

        purpose_label = QLabel(
            f"Цель: {purpose}"
        )
        purpose_label.setWordWrap(True)

        layout.addWidget(purpose_label)

        status = self.booking.get("status", "")

        if status == "cancelled":
            status_text = "Отменено"
            status_color = "#b91c1c"

        elif status == "active" and self.is_completed:
            status_text = "Завершено"
            status_color = "#64748b"

        elif status == "active":
            status_text = "Активно"
            status_color = "#16803c"

        else:
            status_text = "Неизвестно"
            status_color = "#64748b"

        status_label = QLabel(
            f"Статус: {status_text}"
        )
        status_label.setObjectName("booking_status")
        status_label.setStyleSheet(
            f"color: {status_color};"
        )

        layout.addWidget(status_label)

        # Отменить можно только активное бронирование,
        # срок которого ещё не закончился.
        if status == "active" and not self.is_completed:
            self.cancel_button = QPushButton(
                "Отменить бронирование"
            )
            self.cancel_button.setObjectName(
                "cancel_button"
            )
            self.cancel_button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )

            self.cancel_button.clicked.connect(
                self._cancel
            )

            layout.addWidget(self.cancel_button)

    def _cancel(self) -> None:
        """Запрашивает подтверждение отмены."""

        if not isinstance(self.booking_id, int):
            return

        answer = QMessageBox.question(
            self,
            "Отмена бронирования",
            "Вы действительно хотите отменить это бронирование?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer == QMessageBox.StandardButton.Yes:
            self.cancel_requested.emit(
                self.booking_id
            )

    def set_cancel_enabled(self, enabled: bool) -> None:
        """Управляет доступностью кнопки отмены."""

        if hasattr(self, "cancel_button"):
            self.cancel_button.setEnabled(enabled)


class BookingsWidget(QWidget):
    """Экран собственных бронирований пользователя."""

    refresh_requested = Signal(bool)
    cancel_requested = Signal(int)

    def __init__(
        self,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._bookings: list[dict] = []

        self._setup_ui()

    def _setup_ui(self) -> None:
        """Создаёт интерфейс списка бронирований."""

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(10, 10, 10, 10)
        root_layout.setSpacing(12)

        title = QLabel("Мои бронирования")
        title.setStyleSheet(
            """
            font-size: 22px;
            font-weight: bold;
            color: #1e3a5f;
            """
        )

        root_layout.addWidget(title)

        controls = QHBoxLayout()
        controls.setSpacing(15)

        self.show_cancelled_checkbox = QCheckBox(
            "Показывать отменённые"
        )

        self.show_cancelled_checkbox.toggled.connect(
            self._on_cancelled_filter_changed
        )

        self.show_completed_checkbox = QCheckBox(
            "Показывать завершённые"
        )

        self.show_completed_checkbox.toggled.connect(
            self._render_bookings
        )

        self.refresh_button = QPushButton("Обновить")
        self.refresh_button.setObjectName("refresh_button")

        self.refresh_button.clicked.connect(
            self._refresh
        )

        controls.addWidget(
            self.show_cancelled_checkbox
        )
        controls.addWidget(
            self.show_completed_checkbox
        )
        controls.addStretch()
        controls.addWidget(
            self.refresh_button
        )

        root_layout.addLayout(controls)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            "color: #64748b; padding: 3px;"
        )

        root_layout.addWidget(
            self.status_label
        )

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        self.cards_container = QWidget()

        self.cards_layout = QVBoxLayout(
            self.cards_container
        )
        self.cards_layout.setContentsMargins(
            5, 5, 5, 5
        )
        self.cards_layout.setSpacing(10)
        self.cards_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop
        )

        self.scroll_area.setWidget(
            self.cards_container
        )

        root_layout.addWidget(
            self.scroll_area,
            1,
        )

    def _refresh(self) -> None:
        """Запрашивает обновление списка."""

        self.refresh_requested.emit(
            self.show_cancelled_checkbox.isChecked()
        )

    def _on_cancelled_filter_changed(self) -> None:
        """Перезагружает список при изменении фильтра отменённых."""

        self._refresh()

    def set_bookings(
        self,
        bookings: list[dict],
    ) -> None:
        """Сохраняет полученные бронирования и обновляет список."""

        self._bookings = bookings
        self._render_bookings()

    def _get_booking_statistics(self) -> tuple[int, int, int]:
        """Возвращает количество предстоящих, завершённых и отменённых броней."""

        upcoming = 0
        completed = 0
        cancelled = 0

        for booking in self._bookings:
            status = booking.get("status")

            if status == "cancelled":
                cancelled += 1

            elif status == "active":
                if BookingCard._is_completed(
                    booking.get("end_time")
                ):
                    completed += 1
                else:
                    upcoming += 1

        return upcoming, completed, cancelled

    def _render_bookings(self) -> None:
        """Перестраивает список карточек с учётом фильтров."""

        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        upcoming, completed, cancelled = (
            self._get_booking_statistics()
        )

        self.status_label.setText(
            f"Предстоящие и текущие: {upcoming}   |   "
            f"Завершённые: {completed}   |   "
            f"Отменённые: {cancelled}"
        )

        show_completed = (
            self.show_completed_checkbox.isChecked()
        )

        visible_bookings = []

        for booking in self._bookings:
            status = booking.get("status")

            is_completed = (
                status == "active"
                and BookingCard._is_completed(
                    booking.get("end_time")
                )
            )

            if is_completed and not show_completed:
                continue

            visible_bookings.append(booking)

        if not visible_bookings:
            if self._bookings and completed > 0 and not show_completed:
                message = (
                    "Актуальных бронирований нет. "
                    "Включите «Показывать завершённые», "
                    "чтобы посмотреть историю."
                )
            else:
                message = "Бронирований для отображения нет."

            empty_label = QLabel(message)
            empty_label.setWordWrap(True)
            empty_label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )
            empty_label.setStyleSheet(
                """
                color: #64748b;
                font-size: 14px;
                padding: 25px;
                """
            )

            self.cards_layout.addWidget(
                empty_label
            )
            return

        for booking in visible_bookings:
            card = BookingCard(
                booking,
                self.cards_container,
            )

            card.cancel_requested.connect(
                self.cancel_requested.emit
            )

            self.cards_layout.addWidget(card)

    def set_loading(self, loading: bool) -> None:
        """Обновляет состояние загрузки."""

        self.refresh_button.setEnabled(not loading)

        if loading:
            self.status_label.setText(
                "Загрузка бронирований..."
            )

    def set_error(self, message: str) -> None:
        """Показывает ошибку загрузки."""

        self.status_label.setText(
            f"Не удалось загрузить бронирования.\n{message}"
        )
        self.refresh_button.setEnabled(True)

    def set_cancel_loading(
        self,
        loading: bool,
    ) -> None:
        """Обновляет состояние кнопки обновления при отмене."""

        self.refresh_button.setEnabled(not loading)

    def show_message(self, message: str) -> None:
        """Показывает информационное сообщение."""

        self.status_label.setText(message)
