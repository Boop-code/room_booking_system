"""Страница администратора: статистика, управление помещениями
и журнал действий."""

import json
from datetime import datetime, time, timedelta
from typing import Any

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


AUDIT_ACTIONS = {
    "booking_created": "Создано бронирование",
    "booking_cancelled": "Отменено бронирование",
    "create_room": "Создано помещение",
    "update_room": "Изменено помещение",
    "deactivate_room": "Деактивировано помещение",
    "activate_room": "Активировано помещение",
}


def _make_table(headers: list[str]) -> QTableWidget:
    """Создаёт таблицу только для чтения с общими настройками."""

    table = QTableWidget()
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(
        QAbstractItemView.SelectionBehavior.SelectRows
    )
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(
        QHeaderView.ResizeMode.ResizeToContents
    )
    table.horizontalHeader().setStretchLastSection(True)
    return table


def _fill_table(
    table: QTableWidget,
    rows: list[list[str]],
    centered: tuple[int, ...] = (),
) -> None:
    """Заполняет таблицу строками текста."""

    table.setRowCount(len(rows))

    for row, values in enumerate(rows):
        for column, value in enumerate(values):
            item = QTableWidgetItem(value)

            if column in centered:
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            table.setItem(row, column, item)


def _format_datetime(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return "—"

    try:
        result = datetime.fromisoformat(
            value[:-1] + "+00:00" if value.endswith("Z") else value
        )
    except ValueError:
        return value

    if result.tzinfo is not None:
        result = result.astimezone()

    return result.strftime("%d.%m.%Y %H:%M")


class RoomEditDialog(QDialog):
    """Форма создания и редактирования помещения."""

    def __init__(
        self,
        categories: list[dict[str, Any]],
        room: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.room = room

        self.setWindowTitle(
            "Изменение помещения" if room else "Новое помещение"
        )
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.number_edit = QLineEdit()

        self.category_combo = QComboBox()
        for category in categories:
            self.category_combo.addItem(
                str(category.get("name", "")),
                category.get("id"),
            )

        self.capacity_spin = QSpinBox()
        self.capacity_spin.setRange(1, 1000)
        self.capacity_spin.setValue(20)

        self.description_edit = QTextEdit()
        self.description_edit.setFixedHeight(80)

        form.addRow("Название", self.name_edit)
        form.addRow("Номер", self.number_edit)
        form.addRow("Категория", self.category_combo)
        form.addRow("Вместимость", self.capacity_spin)
        form.addRow("Описание", self.description_edit)

        layout.addLayout(form)

        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #b91c1c;")
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        layout.addWidget(self.error_label)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if room is not None:
            self.name_edit.setText(str(room.get("name", "")))
            self.number_edit.setText(str(room.get("room_number", "")))
            index = self.category_combo.findData(room.get("category_id"))
            if index >= 0:
                self.category_combo.setCurrentIndex(index)
            self.capacity_spin.setValue(int(room.get("capacity") or 1))
            self.description_edit.setPlainText(
                str(room.get("description") or "")
            )

    def _on_accept(self) -> None:
        if not self.name_edit.text().strip():
            self._show_error("Укажите название помещения.")
            return

        if not self.number_edit.text().strip():
            self._show_error("Укажите номер помещения.")
            return

        if self.category_combo.currentData() is None:
            self._show_error("Выберите категорию.")
            return

        self.accept()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.show()

    def values(self) -> dict[str, Any]:
        """Возвращает введённые значения."""

        return {
            "name": self.name_edit.text().strip(),
            "room_number": self.number_edit.text().strip(),
            "category_id": self.category_combo.currentData(),
            "capacity": self.capacity_spin.value(),
            "description": (
                self.description_edit.toPlainText().strip() or None
            ),
        }


class AdminWidget(QWidget):
    """Страница администратора."""

    statistics_requested = Signal(object, object)
    audit_requested = Signal()

    room_create_requested = Signal(str, str, int, int, object)
    room_update_requested = Signal(int, str, str, int, int, object)
    room_deactivate_requested = Signal(int)
    room_activate_requested = Signal(int)
    inactive_rooms_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.categories: list[dict[str, Any]] = []
        self.rooms: list[dict[str, Any]] = []
        self.inactive_rooms: list[dict[str, Any]] = []

        # Строки таблицы помещений: сначала активные, затем неактивные.
        self._room_rows: list[dict[str, Any]] = []

        self._setup_ui()

    # Построение интерфейса.

    def _setup_ui(self) -> None:
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)

        content = QFrame()
        content.setObjectName("content")

        layout = QVBoxLayout(content)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(12)

        heading = QLabel("Администрирование")
        heading.setObjectName("section_title")
        layout.addWidget(heading)

        self.status_label = QLabel()
        self.status_label.setObjectName("status_label")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_statistics_tab(), "Статистика")
        self.tabs.addTab(self._build_rooms_tab(), "Помещения")
        self.tabs.addTab(self._build_audit_tab(), "Журнал действий")
        layout.addWidget(self.tabs, 1)

        page_layout.addWidget(content, 1)

        self.tabs.currentChanged.connect(self._on_tab_changed)

    def _build_statistics_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        controls = QHBoxLayout()

        self.stat_from = QDateEdit()
        self.stat_from.setCalendarPopup(True)
        self.stat_from.setDisplayFormat("dd.MM.yyyy")
        self.stat_from.setDate(QDate.currentDate().addDays(-30))

        self.stat_to = QDateEdit()
        self.stat_to.setCalendarPopup(True)
        self.stat_to.setDisplayFormat("dd.MM.yyyy")
        self.stat_to.setDate(QDate.currentDate().addDays(30))

        self.stat_button = QPushButton("Показать")
        self.stat_button.setObjectName("refresh_button")
        self.stat_button.clicked.connect(self._on_statistics_clicked)

        controls.addWidget(QLabel("Период с"))
        controls.addWidget(self.stat_from)
        controls.addWidget(QLabel("по"))
        controls.addWidget(self.stat_to)
        controls.addWidget(self.stat_button)
        controls.addStretch()
        layout.addLayout(controls)

        note = QLabel(
            "Загрузка — доля времени, занятого бронированиями, "
            "от всего периода (24 часа в сутки). "
            "Активные — срок которых ещё не закончился, завершённые — "
            "срок которых уже прошёл. "
            "Часы указаны по времени сервера."
        )
        note.setObjectName("section_description")
        note.setWordWrap(True)
        layout.addWidget(note)

        layout.addWidget(QLabel("Загрузка помещений"))
        self.occupancy_table = _make_table(
            [
                "Помещение",
                "Номер",
                "Категория",
                "Вместимость",
                "Бронирований",
                "Часов занято",
                "Загрузка, %",
            ]
        )
        layout.addWidget(self.occupancy_table, 2)

        bottom = QHBoxLayout()

        left = QVBoxLayout()
        left.addWidget(QLabel("Бронирования по категориям"))
        self.category_table = _make_table(
            [
                "Категория",
                "Активных",
                "Завершённых",
                "Отменённых",
                "Всего",
            ]
        )
        left.addWidget(self.category_table)

        right = QVBoxLayout()
        right.addWidget(QLabel("Самые востребованные часы"))
        self.hours_table = _make_table(
            ["Время начала", "Бронирований", ""]
        )
        right.addWidget(self.hours_table)

        bottom.addLayout(left, 1)
        bottom.addLayout(right, 1)
        layout.addLayout(bottom, 2)

        return tab

    def _build_rooms_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        buttons = QHBoxLayout()

        self.add_room_button = QPushButton("Добавить")
        self.edit_room_button = QPushButton("Изменить")
        self.deactivate_room_button = QPushButton("Деактивировать")
        self.activate_room_button = QPushButton("Активировать")

        for button in (
            self.add_room_button,
            self.edit_room_button,
            self.deactivate_room_button,
            self.activate_room_button,
        ):
            button.setObjectName("refresh_button")
            buttons.addWidget(button)

        buttons.addStretch()
        layout.addLayout(buttons)

        self.rooms_table = _make_table(
            [
                "Помещение",
                "Номер",
                "Категория",
                "Вместимость",
                "Статус",
                "Описание",
            ]
        )
        layout.addWidget(self.rooms_table, 1)

        self.add_room_button.clicked.connect(self._on_add_room)
        self.edit_room_button.clicked.connect(self._on_edit_room)
        self.deactivate_room_button.clicked.connect(
            self._on_deactivate_room
        )
        self.activate_room_button.clicked.connect(
            self._on_activate_room
        )
        self.rooms_table.itemSelectionChanged.connect(
            self._update_room_buttons
        )

        self._update_room_buttons()

        return tab

    def _build_audit_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        controls = QHBoxLayout()
        self.audit_button = QPushButton("Обновить")
        self.audit_button.setObjectName("refresh_button")
        self.audit_button.clicked.connect(self.audit_requested.emit)
        controls.addWidget(self.audit_button)
        controls.addStretch()
        layout.addLayout(controls)

        self.audit_table = _make_table(
            ["Время", "Пользователь", "Действие", "Подробности"]
        )
        layout.addWidget(self.audit_table, 1)

        return tab

    # Обработчики действий.

    def _on_tab_changed(self, index: int) -> None:
        if index == 2:
            self.audit_requested.emit()

    def request_initial_data(self) -> None:
        """Запрашивает данные при открытии страницы."""

        self._on_statistics_clicked()
        self.inactive_rooms_requested.emit()

    def _on_statistics_clicked(self) -> None:
        start_date = self.stat_from.date().toPython()
        end_date = self.stat_to.date().toPython()

        if end_date < start_date:
            self.set_error("Конец периода не может быть раньше начала.")
            return

        start = datetime.combine(start_date, time.min).astimezone()
        end = datetime.combine(
            end_date + timedelta(days=1), time.min
        ).astimezone()

        self.statistics_requested.emit(start, end)

    def _selected_room(self) -> dict[str, Any] | None:
        row = self.rooms_table.currentRow()

        if 0 <= row < len(self._room_rows):
            return self._room_rows[row]

        return None

    def _update_room_buttons(self) -> None:
        """Включает только те кнопки, что подходят выбранному помещению."""

        room = self._selected_room()

        is_selected = room is not None
        is_active = bool(room and room.get("is_active", True))

        self.edit_room_button.setEnabled(is_selected and is_active)
        self.deactivate_room_button.setEnabled(is_selected and is_active)
        self.activate_room_button.setEnabled(is_selected and not is_active)

    def _on_activate_room(self) -> None:
        room = self._selected_room()

        if room is None or room.get("is_active", True):
            return

        self.room_activate_requested.emit(room["id"])

    def _on_add_room(self) -> None:
        dialog = RoomEditDialog(self.categories, parent=self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        values = dialog.values()
        self.room_create_requested.emit(
            values["name"],
            values["room_number"],
            values["category_id"],
            values["capacity"],
            values["description"],
        )

    def _on_edit_room(self) -> None:
        room = self._selected_room()

        if room is None:
            QMessageBox.information(
                self, "Помещение не выбрано", "Выберите помещение в списке."
            )
            return

        dialog = RoomEditDialog(self.categories, room, self)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        values = dialog.values()
        self.room_update_requested.emit(
            room["id"],
            values["name"],
            values["room_number"],
            values["category_id"],
            values["capacity"],
            values["description"],
        )

    def _on_deactivate_room(self) -> None:
        room = self._selected_room()

        if room is None:
            QMessageBox.information(
                self, "Помещение не выбрано", "Выберите помещение в списке."
            )
            return

        answer = QMessageBox.question(
            self,
            "Деактивация помещения",
            f"Деактивировать помещение «{room.get('name')}»?\n"
            "Оно пропадёт из каталога и будет недоступно для брони.",
        )

        if answer == QMessageBox.StandardButton.Yes:
            self.room_deactivate_requested.emit(room["id"])

    # Методы обновления данных (вызываются главным окном).

    def set_catalog(
        self,
        categories: list[dict[str, Any]],
        rooms: list[dict[str, Any]],
    ) -> None:
        """Обновляет список категорий и помещений."""

        self.categories = categories
        self.rooms = rooms

        self._refresh_rooms_table()

    def set_inactive_rooms(self, rooms: list[dict[str, Any]]) -> None:
        """Обновляет список деактивированных помещений."""

        self.inactive_rooms = rooms

        self._refresh_rooms_table()

    def _refresh_rooms_table(self) -> None:
        """Перерисовывает таблицу: активные помещения, затем неактивные."""

        selected_id = None
        current = self._selected_room()

        if current is not None:
            selected_id = current.get("id")

        self._room_rows = [
            *({**room, "is_active": True} for room in self.rooms),
            *({**room, "is_active": False} for room in self.inactive_rooms),
        ]

        _fill_table(
            self.rooms_table,
            [
                [
                    str(room.get("name", "")),
                    str(room.get("room_number", "")),
                    str(room.get("category_name", "")),
                    str(room.get("capacity", "")),
                    "Активно" if room["is_active"] else "Деактивировано",
                    str(room.get("description") or ""),
                ]
                for room in self._room_rows
            ],
            centered=(1, 3, 4),
        )

        gray = QBrush(QColor("#94a3b8"))

        for row, room in enumerate(self._room_rows):
            if not room["is_active"]:
                for column in range(self.rooms_table.columnCount()):
                    item = self.rooms_table.item(row, column)

                    if item is not None:
                        item.setForeground(gray)

            if selected_id is not None and room.get("id") == selected_id:
                self.rooms_table.selectRow(row)

        self._update_room_buttons()

    def set_statistics(self, result: dict[str, Any]) -> None:
        """Показывает статистику за выбранный период."""

        occupancy = result.get("room_occupancy", [])
        by_category = result.get("bookings_by_category", [])
        hours = result.get("popular_hours", [])

        _fill_table(
            self.occupancy_table,
            [
                [
                    str(row.get("room_name", "")),
                    str(row.get("room_number", "")),
                    str(row.get("category_name", "")),
                    str(row.get("capacity", "")),
                    str(row.get("booking_count", 0)),
                    str(row.get("booked_hours", 0)),
                    str(row.get("occupancy_percent", 0)),
                ]
                for row in occupancy
            ],
            centered=(1, 3, 4, 5, 6),
        )

        _fill_table(
            self.category_table,
            [
                [
                    str(row.get("category_name", "")),
                    str(row.get("active_bookings", 0)),
                    str(row.get("completed_bookings", 0)),
                    str(row.get("cancelled_bookings", 0)),
                    str(row.get("total_bookings", 0)),
                ]
                for row in by_category
            ],
            centered=(1, 2, 3, 4),
        )

        maximum = max(
            (int(row.get("booking_count", 0)) for row in hours),
            default=0,
        )

        hour_rows = []
        for row in hours:
            count = int(row.get("booking_count", 0))
            hour = int(row.get("hour", 0))
            bar = "█" * max(1, round(count / maximum * 20)) if maximum else ""
            hour_rows.append([f"{hour:02d}:00", str(count), bar])

        _fill_table(self.hours_table, hour_rows, centered=(0, 1))

        self.status_label.setText("")

    def set_audit(self, entries: list[dict[str, Any]]) -> None:
        """Показывает записи журнала действий."""

        rows = []

        for entry in entries:
            details = entry.get("details")
            details_text = (
                json.dumps(details, ensure_ascii=False)
                if details
                else ""
            )
            action = str(entry.get("action", ""))

            rows.append(
                [
                    _format_datetime(entry.get("created_at")),
                    str(
                        entry.get("full_name")
                        or entry.get("username")
                        or "—"
                    ),
                    AUDIT_ACTIONS.get(action, action),
                    details_text,
                ]
            )

        _fill_table(self.audit_table, rows)
        self.status_label.setText("")

    def set_error(self, message: str) -> None:
        """Показывает сообщение об ошибке."""

        self.status_label.setStyleSheet("color: #b91c1c;")
        self.status_label.setText(message)

    def set_info(self, message: str) -> None:
        """Показывает информационное сообщение."""

        self.status_label.setStyleSheet("color: #15803d;")
        self.status_label.setText(message)

    def set_loading(self, operation: str, loading: bool) -> None:
        """Блокирует кнопки на время запросов."""

        enabled = not loading

        if operation == "get_statistics":
            self.stat_button.setEnabled(enabled)
        elif operation == "get_audit_log":
            self.audit_button.setEnabled(enabled)
        else:
            self.add_room_button.setEnabled(enabled)

            if enabled:
                self._update_room_buttons()
            else:
                self.edit_room_button.setEnabled(False)
                self.deactivate_room_button.setEnabled(False)
                self.activate_room_button.setEnabled(False)
