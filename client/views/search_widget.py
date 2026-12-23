"""Страница поиска свободных помещений по категории, вместимости
и временному интервалу."""

from datetime import date, datetime, time
from typing import Any

from PySide6.QtCore import QDate, QTime, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)


class SearchWidget(QWidget):
    """Поиск помещений, свободных на весь выбранный интервал."""

    # начало, конец, id категории (или None), мин. вместимость (или None)
    search_requested = Signal(object, object, object, object)

    # id помещения, начало, конец
    book_requested = Signal(int, object, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._rooms: list[dict[str, Any]] = []
        self._window: tuple[datetime, datetime] | None = None

        self._setup_ui()
        self._set_default_values()

    def _setup_ui(self) -> None:
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)

        content = QFrame()
        content.setObjectName("content")

        layout = QVBoxLayout(content)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(15)

        heading = QLabel("Поиск свободных помещений")
        heading.setObjectName("section_title")

        description = QLabel(
            "Укажите дату, время, категорию и вместимость — "
            "будут показаны помещения, свободные на весь интервал."
        )
        description.setObjectName("section_description")
        description.setWordWrap(True)

        layout.addWidget(heading)
        layout.addWidget(description)

        filters = QHBoxLayout()
        filters.setSpacing(12)

        self.category_combo = QComboBox()
        self.category_combo.setMinimumWidth(200)
        self.category_combo.addItem("Все категории", None)

        self.capacity_spin = QSpinBox()
        self.capacity_spin.setRange(0, 1000)
        self.capacity_spin.setSpecialValueText("Любая")
        self.capacity_spin.setSuffix(" чел. и более")

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd.MM.yyyy")

        self.start_edit = QTimeEdit()
        self.start_edit.setDisplayFormat("HH:mm")

        self.end_edit = QTimeEdit()
        self.end_edit.setDisplayFormat("HH:mm")

        self.search_button = QPushButton("Найти")
        self.search_button.setObjectName("refresh_button")
        self.search_button.setCursor(Qt.CursorShape.PointingHandCursor)

        for caption, widget in (
            ("Категория", self.category_combo),
            ("Вместимость", self.capacity_spin),
            ("Дата", self.date_edit),
            ("С", self.start_edit),
            ("До", self.end_edit),
        ):
            column = QVBoxLayout()
            column.setSpacing(4)

            label = QLabel(caption)
            label.setObjectName("section_description")

            column.addWidget(label)
            column.addWidget(widget)
            filters.addLayout(column)

        filters.addStretch()
        filters.addWidget(self.search_button, 0, Qt.AlignmentFlag.AlignBottom)

        layout.addLayout(filters)

        self.status_label = QLabel("Задайте условия и нажмите «Найти».")
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(
            ["Помещение", "Номер", "Категория", "Вместимость"]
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
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        for column in (1, 2, 3):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        layout.addWidget(self.table, 1)

        self.book_button = QPushButton("Забронировать выбранное")
        self.book_button.setObjectName("refresh_button")
        self.book_button.setEnabled(False)
        layout.addWidget(self.book_button, 0, Qt.AlignmentFlag.AlignRight)

        page_layout.addWidget(content, 1)

        self.search_button.clicked.connect(self._on_search_clicked)
        self.book_button.clicked.connect(self._on_book_clicked)
        self.table.itemSelectionChanged.connect(self._update_book_button)
        self.start_edit.timeChanged.connect(self._on_start_changed)

    def _set_default_values(self) -> None:
        now = datetime.now()
        start_hour = min(now.hour + 1, 22)

        self.date_edit.setMinimumDate(QDate.currentDate())
        self.date_edit.setDate(QDate.currentDate())
        self.start_edit.setTime(QTime(start_hour, 0))
        self.end_edit.setTime(QTime(min(start_hour + 1, 23), 0))

    def _on_start_changed(self, start: QTime) -> None:
        """Сдвигает окончание, если оно оказалось раньше начала."""

        if self.end_edit.time() <= start:
            self.end_edit.setTime(start.addSecs(3600))

    def set_categories(self, categories: list[dict[str, Any]]) -> None:
        """Заполняет список категорий."""

        current = self.category_combo.currentData()

        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        self.category_combo.addItem("Все категории", None)

        for category in categories:
            self.category_combo.addItem(
                str(category.get("name", "Без названия")),
                category.get("id"),
            )

        index = self.category_combo.findData(current)
        self.category_combo.setCurrentIndex(max(index, 0))
        self.category_combo.blockSignals(False)

    def _read_window(self) -> tuple[datetime, datetime] | None:
        """Собирает интервал из полей формы (в локальном часовом поясе)."""

        day: date = self.date_edit.date().toPython()
        start_time: time = self.start_edit.time().toPython()
        end_time: time = self.end_edit.time().toPython()

        start = datetime.combine(day, start_time).astimezone()
        end = datetime.combine(day, end_time).astimezone()

        if end <= start:
            self.set_error("Время окончания должно быть позже начала.")
            return None

        if start <= datetime.now().astimezone():
            self.set_error("Выберите время в будущем.")
            return None

        return start, end

    def _on_search_clicked(self) -> None:
        window = self._read_window()

        if window is None:
            return

        self._window = window

        capacity = self.capacity_spin.value() or None

        self.search_requested.emit(
            window[0],
            window[1],
            self.category_combo.currentData(),
            capacity,
        )

    def _selected_room(self) -> dict[str, Any] | None:
        row = self.table.currentRow()

        if 0 <= row < len(self._rooms):
            return self._rooms[row]

        return None

    def _update_book_button(self) -> None:
        self.book_button.setEnabled(self._selected_room() is not None)

    def _on_book_clicked(self) -> None:
        room = self._selected_room()

        if room is None or self._window is None:
            return

        room_id = room.get("id")

        if isinstance(room_id, int):
            self.book_requested.emit(room_id, *self._window)

    def set_loading(self, loading: bool) -> None:
        """Блокирует кнопку поиска на время запроса."""

        self.search_button.setEnabled(not loading)

        if loading:
            self.status_label.setText("Выполняется поиск...")

    def set_error(self, message: str) -> None:
        """Показывает сообщение об ошибке."""

        self.status_label.setText(message)

    def set_results(self, rooms: list[dict[str, Any]]) -> None:
        """Показывает найденные свободные помещения."""

        self._rooms = rooms
        self.table.setRowCount(len(rooms))

        if not rooms:
            self.status_label.setText(
                "На выбранный интервал свободных помещений не найдено."
            )
            self._update_book_button()
            return

        self.status_label.setText(f"Свободных помещений: {len(rooms)}")

        for row, room in enumerate(rooms):
            values = [
                str(room.get("name", "")),
                str(room.get("room_number", "")),
                str(room.get("category_name", "")),
                str(room.get("capacity", "")),
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column in (1, 3):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)

        self._update_book_button()
