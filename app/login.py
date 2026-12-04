from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout)

from config import LOGO_PATH


class LoginWindow(QDialog):
    """Вход по логину из таблицы users."""

    authenticated = Signal(dict)
    guest_selected = Signal()

    def __init__(self, db, parent=None) -> None:
        super().__init__(parent)
        self._db = db
        self.setWindowTitle("Вход — Мир киберспорта")
        self.setFixedSize(460, 470)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(34, 26, 34, 26)
        root.setSpacing(12)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter) # type: ignore
        pixmap = QPixmap(str(LOGO_PATH))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(300, 110, Qt.KeepAspectRatio, # type: ignore
                                         Qt.SmoothTransformation)) # type: ignore
        root.addWidget(logo)

        title = QLabel("Вход в приложение")
        title.setAlignment(Qt.AlignCenter) # type: ignore
        title.setStyleSheet("font-size: 17pt; font-weight: bold; color: #123B3A;")
        root.addWidget(title)

        subtitle = QLabel("Введите логин из списка пользователей.\n"
                          "Пароль не требуется (учебная модель).")
        subtitle.setAlignment(Qt.AlignCenter) # type: ignore
        subtitle.setObjectName("CardMuted")
        root.addWidget(subtitle)

        self.login_edit = QLineEdit()
        self.login_edit.setPlaceholderText("Логин, например admin")
        self.login_edit.returnPressed.connect(self._login)
        root.addWidget(self.login_edit)

        self.error_label = QLabel()
        self.error_label.setStyleSheet("color: #C0392B; font-weight: bold;")
        self.error_label.setAlignment(Qt.AlignCenter) # type: ignore
        self.error_label.setWordWrap(True)
        root.addWidget(self.error_label)

        login_button = QPushButton("Войти")
        login_button.setObjectName("AccentButton")
        login_button.setMinimumHeight(38)
        login_button.clicked.connect(self._login)
        root.addWidget(login_button)

        guest_button = QPushButton("Продолжить как гость")
        guest_button.clicked.connect(self._guest)
        root.addWidget(guest_button)

        hint = QLabel("Демо-логины: admin · manager1 · client01")
        hint.setAlignment(Qt.AlignCenter) # type: ignore
        hint.setObjectName("CardMuted")
        root.addWidget(hint)

        self.login_edit.setFocus()

    def _login(self) -> None:
        login = self.login_edit.text().strip()
        if not login:
            self.error_label.setText("Введите логин.")
            return
        user = self._db.authenticate(login)
        if user is None:
            self.error_label.setText(
                f"Пользователь «{login}» не найден. Проверьте логин."
            )
            return
        self.error_label.clear()
        self.authenticated.emit(user)

    def _guest(self) -> None:
        self.guest_selected.emit()
