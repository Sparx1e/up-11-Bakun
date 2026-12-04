from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from config import money, image_path
from app.widgets import ProductCard


class ProductDialog(QDialog):
    """Подробная информация о модели и её вариантах."""

    add_requested = Signal(int, int)

    def __init__(self, db, product_id: int, guest: bool,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._guest = guest
        self._variants = db.get_product_variants(product_id)
        row = db.fetch_one(
            """SELECT name, category, subcategory, manufacturer, description,
                      composition, image_path, base_price, discount_percent,
                      price, total_quantity
               FROM v_products WHERE product_id = %s""",
            (product_id,),
        )
        self.setWindowTitle("Карточка товара")
        self.setMinimumSize(720, 480)

        (name, category, subcategory, manufacturer, description,
         composition, img, base_price, discount, price, total) = row

        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(20)

        image = QLabel()
        image.setFixedSize(300, 300)
        image.setAlignment(Qt.AlignCenter) # type: ignore
        pixmap = QPixmap(str(image_path(img)))
        if not pixmap.isNull():
            image.setPixmap(pixmap.scaled(290, 290, Qt.KeepAspectRatio, # type: ignore
                                          Qt.SmoothTransformation)) # type: ignore
        image.setStyleSheet("background:#FFFFFF; border:1px solid #D9ECE6;"
                            " border-radius:10px;")
        root.addWidget(image, 0, Qt.AlignTop) # type: ignore

        info = QVBoxLayout()
        info.setSpacing(8)
        title = QLabel(f"{manufacturer} | {name}")
        title.setStyleSheet("font-size: 16pt; font-weight: bold;")
        title.setWordWrap(True)
        info.addWidget(title)

        info.addWidget(QLabel(f"Категория: {category} / {subcategory or '—'}"))
        desc = QLabel(description or "")
        desc.setWordWrap(True)
        desc.setObjectName("CardMuted")
        info.addWidget(desc)

        info.addWidget(QLabel(f"Состав: {composition or '—'}"))

        if discount:
            old = QLabel(money(base_price))
            old.setStyleSheet("color:#C0392B; text-decoration: line-through;")
            info.addWidget(old)
        price_label = QLabel(money(price))
        price_label.setStyleSheet("font-size: 18pt; font-weight: bold;")
        info.addWidget(price_label)
        info.addWidget(QLabel(f"Всего на складе: {total} шт."))

        variants_title = QLabel("Варианты исполнения")
        variants_title.setStyleSheet("font-weight: bold; margin-top: 6px;")
        info.addWidget(variants_title)

        self.variant_box = QComboBox()
        for stock_item_id, variant_name, _hex, quantity, variant_price in self._variants:
            state = "нет в наличии" if quantity == 0 else f"{quantity} шт."
            self.variant_box.addItem(
                f"{variant_name} — {money(variant_price)} — {state}", stock_item_id
            )
        info.addWidget(self.variant_box)

        buttons = QDialogButtonBox()
        add_button = QPushButton("Добавить в корзину")
        add_button.setObjectName("AccentButton")
        add_button.setEnabled(not guest)
        add_button.clicked.connect(self._add)
        buttons.addButton(add_button, QDialogButtonBox.AcceptRole) # type: ignore
        close_button = buttons.addButton("Закрыть", QDialogButtonBox.RejectRole) # type: ignore
        close_button.clicked.connect(self.reject)
        info.addWidget(buttons)

        info.addStretch(1)
        root.addLayout(info, 1)

    def _add(self) -> None:
        stock_item_id = self.variant_box.currentData()
        if stock_item_id is not None:
            self.add_requested.emit(int(stock_item_id), 1)
            self.accept()


class CatalogPage(QWidget):
    """Каталог с поиском, фильтром и сортировкой."""

    add_to_cart = Signal(int, int)
    status_message = Signal(str)

    def __init__(self, db, user: dict | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._user = user
        self._guest = user is None
        self._build()
        self.reload()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        filters = QHBoxLayout()
        filters.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по наименованию товара...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.reload)
        filters.addWidget(self.search_edit, 3)

        self.category_box = QComboBox()
        self.category_box.addItem("Все категории", None)
        for _cid, name in self._db.get_categories():
            self.category_box.addItem(name, name)
        self.category_box.currentIndexChanged.connect(self.reload)
        filters.addWidget(self.category_box, 2)

        self.sort_box = QComboBox()
        self.sort_box.addItem("По названию", "name")
        self.sort_box.addItem("Цена: по возрастанию", "price_asc")
        self.sort_box.addItem("Цена: по убыванию", "price_desc")
        self.sort_box.addItem("По остатку", "stock_desc")
        self.sort_box.currentIndexChanged.connect(self.reload)
        filters.addWidget(self.sort_box, 2)

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.reload)
        filters.addWidget(refresh, 0)

        root.addLayout(filters)

        self.summary = QLabel()
        self.summary.setObjectName("CardMuted")
        root.addWidget(self.summary)

        self.scroll = QScrollArea() # type: ignore
        self.scroll.setWidgetResizable(True) # type: ignore
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) # type: ignore
        self.container = QWidget()
        self.grid = QGridLayout(self.container)
        self.grid.setContentsMargins(0, 0, 4, 0)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignTop) # type: ignore
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.scroll.setWidget(self.container) # type: ignore
        root.addWidget(self.scroll, 1) # type: ignore

    def set_user(self, user: dict | None) -> None:
        self._user = user
        self._guest = user is None
        self.reload()

    def reload(self) -> None:
        search = self.search_edit.text() if hasattr(self, "search_edit") else ""
        category = self.category_box.currentData() if hasattr(self, "category_box") else None
        sort = self.sort_box.currentData() if hasattr(self, "sort_box") else "name"

        products = self._db.get_products(search, category, sort)
        self._clear_grid()

        columns = 2
        for index, product in enumerate(products):
            card = ProductCard(product, self._db, guest=self._guest)
            card.add_requested.connect(self.add_to_cart)
            card.details_requested.connect(self._open_details)
            self.grid.addWidget(card, index // columns, index % columns)

        self.summary.setText(
            f"Найдено моделей: {len(products)}"
            + (f" · фильтр: {category}" if category else "")
            + (f" · поиск: «{search}»" if search else "")
        )

    def _clear_grid(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget() # type: ignore
            if widget is not None:
                widget.deleteLater()

    def _open_details(self, product_id: int) -> None:
        dialog = ProductDialog(self._db, product_id, self._guest, self)
        dialog.add_requested.connect(self.add_to_cart)
        dialog.exec()
