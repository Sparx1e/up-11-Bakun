from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget)

from config import APP_NAME, ICON_PATH, LOGO_PATH
from app.cart import CartPage
from app.catalog import CatalogPage
from app.orders import OrdersPage


class MainWindow(QMainWindow):
    """Главный экран: каталог, корзина, заказы."""

    logout_requested = Signal()

    def __init__(self, db, user: dict | None, parent=None) -> None:
        super().__init__(parent)
        self._db = db
        self._user = user
        self._guest = user is None
        self.setWindowTitle(f"{APP_NAME} — Игровой каталог")
        self.resize(1280, 820)
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self._build()
        self._load_data()

    def _build(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(18, 10, 18, 10)
        header_layout.setSpacing(14)

        logo = QLabel()
        pixmap = QPixmap(str(LOGO_PATH))
        if not pixmap.isNull():
            logo.setPixmap(pixmap.scaled(210, 52, Qt.KeepAspectRatio, # type: ignore
                                         Qt.SmoothTransformation)) # type: ignore
        header_layout.addWidget(logo)

        title = QLabel("Каталог игровой периферии")
        title.setObjectName("AppTitle")
        header_layout.addWidget(title)
        header_layout.addStretch(1)

        if self._guest:
            role_text = "Гость"
            name_text = "Гостевой просмотр"
        else:
            role_text = self._user["role"] # type: ignore
            name_text = self._user["full_name"] # type: ignore

        self.user_label = QLabel(name_text)
        self.user_label.setObjectName("UserLabel")
        header_layout.addWidget(self.user_label)

        self.role_badge = QLabel(role_text)
        self.role_badge.setObjectName("RoleBadge")
        header_layout.addWidget(self.role_badge)

        logout = QPushButton("Выйти")
        logout.clicked.connect(self.logout_requested)
        header_layout.addWidget(logout)

        root.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        root.addWidget(self.tabs, 1)

        self.catalog_page = CatalogPage(self._db, self._user)
        self.catalog_page.add_to_cart.connect(self._add_to_cart)
        self.catalog_page.status_message.connect(self.statusBar().showMessage)
        self.tabs.addTab(self.catalog_page, "Каталог")

        self.cart_page: CartPage | None = None
        self.orders_page: OrdersPage | None = None

        if not self._guest:
            self.cart_page = CartPage(self._db, self._user) # type: ignore
            self.cart_page.order_created.connect(self._order_created)
            self.cart_page.status_message.connect(self.statusBar().showMessage)
            self.tabs.addTab(self.cart_page, "Корзина")

            self.orders_page = OrdersPage(self._db, self._user) # type: ignore
            self.orders_page.status_message.connect(self.statusBar().showMessage)
            self.orders_page.data_changed.connect(self._refresh_catalog)
            tab_title = "Мои заказы" if self._user["role_code"] == "client" else "Заказы" # type: ignore
            self.tabs.addTab(self.orders_page, tab_title)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Готово")

    def _load_data(self) -> None:
        stats = self._db.get_statistics()
        self.statusBar().showMessage(
            f"Моделей: {stats['products']} · позиций: {stats['stock_items']} · "
            f"заказов: {stats['orders']} · остаток: {stats['stock_total']} шт."
        )

    def _add_to_cart(self, stock_item_id: int, quantity: int) -> None:
        if self._guest or self.cart_page is None:
            return
        self.cart_page.add_item(stock_item_id, quantity)
        self.tabs.setCurrentWidget(self.cart_page)

    def _order_created(self, order_id: int) -> None:
        self.statusBar().showMessage(f"Оформлен заказ № {order_id}")
        self._refresh_catalog()
        if self.orders_page is not None:
            self.orders_page.reload()

    def _refresh_catalog(self) -> None:
        self.catalog_page.reload()
