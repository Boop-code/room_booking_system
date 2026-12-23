"""Окно авторизации пользователя."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QLayout,
    QWidget,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
)


class RegisterDialog(QDialog):
    """Форма регистрации нового пользователя."""

    register_requested = Signal(str, str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setWindowTitle("Регистрация")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(10)

        title = QLabel("Регистрация")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title)

        self.full_name_input = QLineEdit()
        self.full_name_input.setPlaceholderText("Фамилия Имя Отчество")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText(
            "Логин (3–32 символа: латиница, цифры, . - _)"
        )

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Пароль (не менее 8 символов)")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)

        self.repeat_input = QLineEdit()
        self.repeat_input.setPlaceholderText("Повторите пароль")
        self.repeat_input.setEchoMode(QLineEdit.EchoMode.Password)

        for caption, widget in (
            ("ФИО", self.full_name_input),
            ("Логин", self.username_input),
            ("Пароль", self.password_input),
            ("Повтор пароля", self.repeat_input),
        ):
            layout.addWidget(QLabel(caption))
            layout.addWidget(widget)

        self.message_label = QLabel()
        self.message_label.setWordWrap(True)
        self.message_label.hide()
        layout.addWidget(self.message_label)

        self.submit_button = QPushButton("Зарегистрироваться")
        self.submit_button.clicked.connect(self._on_submit)
        self.repeat_input.returnPressed.connect(self._on_submit)
        layout.addWidget(self.submit_button)

    def _on_submit(self) -> None:
        full_name = self.full_name_input.text().strip()
        username = self.username_input.text().strip()
        password = self.password_input.text()

        if not full_name or not username or not password:
            self.show_error("Заполните все поля.")
            return

        if password != self.repeat_input.text():
            self.show_error("Пароли не совпадают.")
            return

        self.message_label.hide()
        self.submit_button.setEnabled(False)
        self.submit_button.setText("Отправка...")

        self.register_requested.emit(username, password, full_name)

    def _reset_button(self) -> None:
        self.submit_button.setEnabled(True)
        self.submit_button.setText("Зарегистрироваться")

    def show_error(self, message: str) -> None:
        """Показывает ошибку регистрации."""

        self._reset_button()
        self.message_label.setStyleSheet("color: #b91c1c;")
        self.message_label.setText(message)
        self.message_label.show()

    def show_success(self) -> None:
        """Закрывает форму после успешной регистрации."""

        self._reset_button()
        self.accept()


class LoginWindow(QWidget):
    """Форма входа в систему бронирования помещений."""

    login_requested = Signal(str, str)
    register_requested = Signal(str, str, str)

    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle(
            "Система бронирования помещений — Вход"
        )

        self._build_interface()
        self._connect_signals()

    def _build_interface(self) -> None:
        """Создаёт элементы интерфейса."""

        self.setStyleSheet(
            """
            QWidget {
                background-color: #f3f6fb;
                color: #1f2937;
                font-family: "Segoe UI";
                font-size: 14px;
            }

            QFrame#login_card {
                background-color: white;
                border: 1px solid #e5eaf2;
                border-radius: 14px;
            }

            QLabel#title {
                font-size: 24px;
                font-weight: bold;
                color: #1e3a5f;
            }

            QLabel#subtitle {
                color: #64748b;
                font-size: 13px;
            }

            QLabel.field_label {
                font-weight: 600;
                color: #334155;
            }

            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 7px;
                padding: 11px;
                min-height: 20px;
            }

            QLineEdit:focus {
                border: 1px solid #2878e5;
            }

            QPushButton#login_button {
                background-color: #2878e5;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 12px;
                font-weight: bold;
            }

            QPushButton#login_button:hover {
                background-color: #1d65c5;
            }

            QPushButton#login_button:disabled {
                background-color: #94a3b8;
            }

            QPushButton#register_button {
                background-color: white;
                color: #1d65c5;
                border: 1px solid #2878e5;
                border-radius: 7px;
                padding: 11px;
                font-weight: bold;
            }

            QPushButton#register_button:hover {
                background-color: #eaf2ff;
            }

            QLabel#error_label {
                color: #dc2626;
                font-size: 12px;
            }
            """
        )

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(30, 25, 30, 25)

        # Окно всегда ровно по размеру содержимого: ничего не налезает
        # друг на друга, а при перетаскивании окно не дёргается.
        root_layout.setSizeConstraint(
            QLayout.SizeConstraint.SetFixedSize
        )

        card = QFrame()
        card.setObjectName("login_card")
        card.setMinimumWidth(380)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card_layout.setSpacing(15)

        title = QLabel("Вход в систему")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel(
            "Бронирование и управление расписанием помещений"
        )
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        username_label = QLabel("Логин")
        username_label.setProperty("class", "field_label")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText(
            "Введите логин"
        )

        password_label = QLabel("Пароль")
        password_label.setProperty("class", "field_label")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText(
            "Введите пароль"
        )
        self.password_input.setEchoMode(
            QLineEdit.EchoMode.Password
        )

        self.error_label = QLabel()
        self.error_label.setObjectName("error_label")
        self.error_label.setWordWrap(True)
        self.error_label.hide()

        self.login_button = QPushButton("Войти")
        self.login_button.setObjectName("login_button")
        self.login_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.register_button = QPushButton("Регистрация")
        self.register_button.setObjectName("register_button")
        self.register_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.status_label = QLabel()
        self.status_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.status_label.setStyleSheet(
            "color: #64748b; font-size: 12px;"
        )

        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(15)

        card_layout.addWidget(username_label)
        card_layout.addWidget(self.username_input)

        card_layout.addWidget(password_label)
        card_layout.addWidget(self.password_input)

        card_layout.addWidget(self.error_label)
        card_layout.addWidget(self.login_button)
        card_layout.addWidget(self.register_button)
        card_layout.addWidget(self.status_label)

        root_layout.addWidget(card)

    def _connect_signals(self) -> None:
        """Подключает обработчики событий."""

        self.login_button.clicked.connect(
            self._on_login_clicked
        )

        self.password_input.returnPressed.connect(
            self._on_login_clicked
        )

        self.register_button.clicked.connect(
            self._open_register_dialog
        )

    def _on_login_clicked(self) -> None:
        """Обрабатывает нажатие кнопки входа."""

        username = self.username_input.text().strip()
        password = self.password_input.text()

        if not username or not password:
            self.show_error(
                "Заполните оба поля."
            )
            return

        self.error_label.hide()

        self.login_button.setEnabled(False)
        self.login_button.setText("Выполняется вход...")
        self.status_label.setText(
            "Подключение к серверу..."
        )

        self.login_requested.emit(
            username,
            password,
        )

    def _open_register_dialog(self) -> None:
        """Открывает форму регистрации."""

        self._register_dialog = RegisterDialog(self)
        self._register_dialog.register_requested.connect(
            self.register_requested.emit
        )
        self._register_dialog.exec()
        self._register_dialog = None

    def on_register_succeeded(self, message: str) -> None:
        """Обрабатывает успешную регистрацию."""

        dialog = getattr(self, "_register_dialog", None)

        if dialog is not None:
            username = dialog.username_input.text().strip()
            dialog.show_success()
            self.username_input.setText(username)
            self.password_input.setFocus()

        self.status_label.setText(
            "Регистрация выполнена. Теперь можно войти."
        )

    def on_register_failed(self, message: str) -> None:
        """Показывает ошибку регистрации в форме."""

        dialog = getattr(self, "_register_dialog", None)

        if dialog is not None:
            dialog.show_error(message)

    def show_error(self, message: str) -> None:
        """Показывает сообщение об ошибке."""

        self.error_label.setText(message)
        self.error_label.show()

        self.login_button.setEnabled(True)
        self.login_button.setText("Войти")
        self.status_label.clear()

        self.password_input.clear()
        self.password_input.setFocus()

    def show_login_ready(self) -> None:
        """Возвращает форму в исходное состояние."""

        self.login_button.setEnabled(True)
        self.login_button.setText("Войти")
        self.status_label.clear()
        self.error_label.hide()

        self.password_input.clear()
        self.username_input.setFocus()