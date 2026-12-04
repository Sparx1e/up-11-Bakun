from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from config import APP_NAME, APP_VERSION, ICON_PATH, ORG_NAME
from database import Database
from app.login import LoginWindow
from app.main_window import MainWindow
from app.styles import MAIN_QSS


class Application:
    """Управляет переходом «вход --> главное окно --> выход»."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.db = Database()
        self.login_window: LoginWindow | None = None
        self.main_window: MainWindow | None = None

    def start(self) -> None:
        self.show_login()

    def show_login(self) -> None:
        if self.main_window is not None:
            self.main_window.close()
            self.main_window = None

        self.login_window = LoginWindow(self.db)
        self.login_window.authenticated.connect(self.open_main)
        self.login_window.guest_selected.connect(lambda: self.open_main(None))
        self.login_window.open()

    def open_main(self, user: dict | None) -> None:
        if self.login_window is not None:
            self.login_window.close()
            self.login_window = None
        self.main_window = MainWindow(self.db, user)
        self.main_window.logout_requested.connect(self.show_login)
        self.main_window.show()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORG_NAME)
    app.setStyleSheet(MAIN_QSS)
    if ICON_PATH.exists():
        app.setWindowIcon(QIcon(str(ICON_PATH)))

    try:
        controller = Application(app)
    except Exception as error:
        QMessageBox.critical(
            None, "Ошибка подключения",
            "Не удалось подключиться к базе данных.\n\n"
            f"{error}\n\nПроверьте, что PostgreSQL запущен и выполнены "
            "команды:\n  python db/import_data.py"
        )
        return 1

    controller.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
