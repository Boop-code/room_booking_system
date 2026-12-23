"""Диалог создания бронирования помещения."""

from datetime import datetime, time, timedelta
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from shared.scheduling import (
    DEFAULT_WORKING_HOURS,
    extract_busy_intervals,
    find_free_intervals,
    format_interval,
    parse_datetime,
)


class RoomScheduleDialog(QDialog):
    """Окно просмотра расписания выбранного помещения."""

    def __init__(
        self,
        bookings: list[dict[str, Any]],
        room_name: str,
        parent: QWidget | None = None,
        window: tuple[datetime, datetime] | None = None,
    ) -> None:
        super().__init__(parent)

        self.bookings = bookings
        self.window = window

        self.setWindowTitle(f"Расписание: {room_name}")
        self.resize(850, 430)
        self.setMinimumSize(650, 320)

        self._setup_ui(room_name)
        self._populate_table()

    def _setup_ui(self, room_name: str) -> None:
        """Создаёт интерфейс окна расписания."""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Расписание помещения")
        title.setStyleSheet(
            "font-size: 20px; font-weight: bold; color: #1e3a5f;"
        )

        room_label = QLabel(room_name)
        room_label.setStyleSheet(
            "font-size: 14px; color: #64748b;"
        )

        self.count_label = QLabel()
        self.count_label.setStyleSheet(
            "color: #64748b; padding: 5px 0;"
        )

        self.free_label = QLabel()
        self.free_label.setWordWrap(True)
        self.free_label.setStyleSheet(
            "color: #15803d; background: #f0fdf4; "
            "border: 1px solid #bbf7d0; border-radius: 6px; "
            "padding: 8px;"
        )
        self.free_label.hide()

        layout.addWidget(title)
        layout.addWidget(room_label)
        layout.addWidget(self.count_label)
        layout.addWidget(self.free_label)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            [
                "Начало",
                "Окончание",
                "Цель бронирования",
                "Статус",
            ]
        )

        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            0,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            1,
            QHeaderView.ResizeMode.ResizeToContents,
        )
        header.setSectionResizeMode(
            2,
            QHeaderView.ResizeMode.Stretch,
        )
        header.setSectionResizeMode(
            3,
            QHeaderView.ResizeMode.ResizeToContents,
        )

        layout.addWidget(self.table, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close
        )
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)

        layout.addWidget(buttons)

    @staticmethod
    def _format_datetime(value: Any) -> str:
        """Преобразует дату сервера в удобный формат."""

        if not isinstance(value, str) or not value:
            return "—"

        normalized_value = (
            value[:-1] + "+00:00"
            if value.endswith("Z")
            else value
        )

        try:
            result = datetime.fromisoformat(normalized_value)

            if result.tzinfo is not None:
                result = result.astimezone()

            return result.strftime("%d.%m.%Y %H:%M")

        except ValueError:
            return value

    @staticmethod
    def _format_status(value: Any) -> str:
        """Преобразует системный статус в понятный пользователю."""

        statuses = {
            "active": "Активно",
            "cancelled": "Отменено",
        }

        if not isinstance(value, str):
            return "Неизвестно"

        return statuses.get(value.lower(), value)

    def _booking_status(self, booking: dict[str, Any]) -> str:
        """Статус брони; прошедшие активные брони считаются завершёнными."""

        status = booking.get("status")

        if status == "active":
            end = parse_datetime(booking.get("end_time"))

            if end is not None and end <= datetime.now().astimezone():
                return "Завершено"

        return self._format_status(status)

    def _show_free_intervals(self) -> None:
        """Показывает свободные интервалы выбранного периода."""

        if self.window is None:
            return

        start, end = self.window
        start = max(start, datetime.now().astimezone())

        open_time, close_time = DEFAULT_WORKING_HOURS
        caption = f"{open_time:%H:%M}–{close_time:%H:%M}"

        if end <= start:
            return

        free = find_free_intervals(
            extract_busy_intervals(self.bookings),
            start,
            end,
        )

        if free:
            self.free_label.setText(
                f"Свободное время (рабочие часы {caption}): "
                + "; ".join(format_interval(item) for item in free)
            )
        else:
            self.free_label.setText(
                f"В рабочие часы ({caption}) свободного времени "
                "на выбранный период нет."
            )

        self.free_label.show()

    def _populate_table(self) -> None:
        """Заполняет таблицу полученными бронированиями."""

        self._show_free_intervals()

        self.table.setRowCount(len(self.bookings))

        if not self.bookings:
            self.count_label.setText(
                "На выбранный период бронирований нет. "
                "Помещение свободно."
            )
            return

        self.count_label.setText(
            f"Найдено бронирований: {len(self.bookings)}"
        )

        for row, booking in enumerate(self.bookings):
            values = [
                self._format_datetime(
                    booking.get("start_time")
                ),
                self._format_datetime(
                    booking.get("end_time")
                ),
                str(booking.get("purpose") or "—"),
                self._booking_status(booking),
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )

                if column in (0, 1, 3):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                self.table.setItem(row, column, item)

            self.table.setRowHeight(row, 42)


class BookingDialog(QDialog):
    """Форма создания бронирования."""

    create_requested = Signal(int, object, object, str)
    schedule_requested = Signal(int, object, object)

    def __init__(
        self,
        rooms: list[dict],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.rooms = rooms
        self._schedule_window: tuple[datetime, datetime] | None = None

        self.setWindowTitle("Новое бронирование")
        self.setMinimumWidth(480)

        self._setup_ui()
        self._populate_rooms()
        self._set_default_dates()

    def _setup_ui(self) -> None:
        """Создаёт элементы интерфейса."""

        layout = QVBoxLayout(self)

        title = QLabel("Бронирование помещения")
        title.setStyleSheet(
            "font-size: 20px; font-weight: bold;"
        )

        description = QLabel(
            "Выберите помещение и укажите период бронирования."
        )
        description.setWordWrap(True)

        layout.addWidget(title)
        layout.addWidget(description)

        form = QFormLayout()

        self.room_combo = QComboBox()
        self.room_combo.currentIndexChanged.connect(
            self._on_room_changed
        )

        form.addRow("Помещение:", self.room_combo)

        self.start_edit = QDateTimeEdit()
        self.start_edit.setCalendarPopup(True)
        self.start_edit.setDisplayFormat(
            "dd.MM.yyyy HH:mm"
        )
        self.start_edit.setMinimumDateTime(
            datetime.now().astimezone()
        )

        form.addRow("Начало:", self.start_edit)

        self.end_edit = QDateTimeEdit()
        self.end_edit.setCalendarPopup(True)
        self.end_edit.setDisplayFormat(
            "dd.MM.yyyy HH:mm"
        )

        form.addRow("Окончание:", self.end_edit)

        self.purpose_edit = QTextEdit()
        self.purpose_edit.setPlaceholderText(
            "Например: проведение лабораторной работы"
        )
        self.purpose_edit.setMaximumHeight(90)

        form.addRow("Цель:", self.purpose_edit)

        layout.addLayout(form)

        self.schedule_button = QPushButton(
            "Посмотреть расписание"
        )
        self.schedule_button.clicked.connect(
            self._request_schedule
        )

        layout.addWidget(self.schedule_button)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel
        )

        self.create_button = QPushButton(
            "Забронировать"
        )
        self.buttons.addButton(
            self.create_button,
            QDialogButtonBox.ButtonRole.AcceptRole,
        )

        self.create_button.clicked.connect(
            self._submit
        )

        self.buttons.rejected.connect(self.reject)

        layout.addWidget(self.buttons)

    def _populate_rooms(self) -> None:
        """Заполняет список доступных помещений."""

        self.room_combo.clear()

        for room in self.rooms:
            if not room.get("is_active", False):
                continue

            room_id = room.get("id")

            if not isinstance(room_id, int):
                continue

            name = room.get("name", "Помещение")
            number = room.get("room_number", "")
            capacity = room.get("capacity", 0)

            label = (
                f"{name} ({number}), "
                f"вместимость: {capacity}"
            )

            self.room_combo.addItem(
                label,
                room_id,
            )

        if self.room_combo.count() == 0:
            self.room_combo.addItem(
                "Нет доступных помещений",
                None,
            )

    def _set_default_dates(self) -> None:
        """Устанавливает начальные значения дат."""

        now = datetime.now().astimezone()

        start = now + timedelta(hours=1)
        start = start.replace(
            minute=0,
            second=0,
            microsecond=0,
        )

        end = start + timedelta(hours=1)

        self.start_edit.setDateTime(start)
        self.end_edit.setDateTime(end)

        self.end_edit.setMinimumDateTime(start)

    def _on_room_changed(self) -> None:
        """Обрабатывает изменение выбранного помещения."""

        self.status_label.clear()

    def _request_schedule(self) -> None:
        """Запрашивает расписание выбранного помещения."""

        room_id = self.room_combo.currentData()

        if room_id is None:
            QMessageBox.warning(
                self,
                "Помещение не выбрано",
                "Нет доступных помещений для бронирования.",
            )
            return

        start = self.start_edit.dateTime().toPython()
        end = self.end_edit.dateTime().toPython()

        if end <= start:
            QMessageBox.warning(
                self,
                "Некорректный период",
                "Время окончания должно быть позже времени начала.",
            )
            return

        # Запрашиваем расписание на целые сутки, чтобы можно было
        # показать свободные интервалы, а не только занятые.
        window_start = datetime.combine(start.date(), time.min).astimezone()
        window_end = datetime.combine(
            end.date() + timedelta(days=1), time.min
        ).astimezone()

        self._schedule_window = (window_start, window_end)

        self.schedule_requested.emit(
            room_id,
            window_start,
            window_end,
        )

    def set_period(self, start: datetime, end: datetime) -> None:
        """Устанавливает период бронирования (например, из поиска)."""

        self.start_edit.setDateTime(start)
        self.end_edit.setMinimumDateTime(start)
        self.end_edit.setDateTime(end)

    def _submit(self) -> None:
        """Проверяет форму и отправляет запрос."""

        room_id = self.room_combo.currentData()

        if room_id is None:
            QMessageBox.warning(
                self,
                "Помещение не выбрано",
                "Выберите помещение для бронирования.",
            )
            return

        start = self.start_edit.dateTime().toPython()
        end = self.end_edit.dateTime().toPython()

        if end <= start:
            QMessageBox.warning(
                self,
                "Некорректный период",
                "Время окончания должно быть позже времени начала.",
            )
            return

        purpose = self.purpose_edit.toPlainText().strip()

        if not purpose:
            QMessageBox.warning(
                self,
                "Не указана цель",
                "Укажите цель бронирования.",
            )
            return

        if len(purpose) > 500:
            QMessageBox.warning(
                self,
                "Слишком длинный текст",
                "Цель бронирования не должна превышать 500 символов.",
            )
            return

        self.create_button.setEnabled(False)
        self.status_label.setText(
            "Отправка запроса..."
        )

        self.create_requested.emit(
            room_id,
            start.astimezone(),
            end.astimezone(),
            purpose,
        )

    def set_loading(self, loading: bool) -> None:
        """Обновляет состояние формы."""

        self.create_button.setEnabled(not loading)
        self.schedule_button.setEnabled(not loading)

        if loading:
            self.status_label.setText(
                "Выполняется запрос к серверу..."
            )

    def show_error(self, message: str) -> None:
        """Показывает ошибку сервера."""

        self.create_button.setEnabled(True)
        self.schedule_button.setEnabled(True)

        self.status_label.setText(message)

    def show_success(self, message: str) -> None:
        """Показывает результат успешного бронирования."""

        self.create_button.setEnabled(True)
        self.status_label.setText(message)

    def show_schedule(
        self,
        bookings: list[dict],
    ) -> None:
        """Открывает отдельное окно с расписанием помещения."""

        self.schedule_button.setEnabled(True)

        room_name = self.room_combo.currentText()

        dialog = RoomScheduleDialog(
            bookings=bookings,
            room_name=room_name,
            parent=self,
            window=self._schedule_window,
        )
        dialog.exec()
