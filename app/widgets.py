from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QSizePolicy, QSpinBox, QVBoxLayout,
                               QWidget)

from config import (COLOR_DISCOUNT, COLOR_LOW_STOCK, COLOR_OUT_OF_STOCK,
                    LOW_STOCK_LIMIT, money, image_path)


class ProductCard(QFrame):
    """Карточка каталога: изображение, описание, варианты, цена."""

    add_requested = Signal(int, int)     
    details_requested = Signal(int)       


    def __init__(self, product: tuple, db, guest: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ProductCard")
        self.setFrameShape(QFrame.StyledPanel) # type: ignore
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed) # type: ignore
        self.setMinimumHeight(190)

        (self.product_id, self.name, self.category, self.subcategory,
         self.manufacturer, self.description, self.composition,
         self.image_path, self.base_price, self.discount_percent,
         self.price, self.total_quantity) = product

        self._db = db
        self._guest = guest
        self._variants = db.get_product_variants(self.product_id)

        self._build()
        self._apply_highlight()

    def _build(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(14)

        image = QLabel()
        image.setFixedSize(130, 130)
        image.setAlignment(Qt.AlignCenter) # type: ignore
        pixmap = QPixmap(str(image_path(self.image_path)))
        if not pixmap.isNull():
            image.setPixmap(pixmap.scaled(126, 126, Qt.KeepAspectRatio, # type: ignore
                                          Qt.SmoothTransformation)) # type: ignore
        image.setStyleSheet("background: #FFFFFF; border: 1px solid #E2F0EC;"
                            " border-radius: 8px;")
        root.addWidget(image, 0, Qt.AlignTop) # type: ignore

        text = QVBoxLayout()
        text.setSpacing(4)

        title = QLabel(f"{self.manufacturer} | {self.name}")
        title.setObjectName("CardTitle")
        title.setWordWrap(True)
        text.addWidget(title)

        category = QLabel(f"{self.category} · {self.subcategory or '—'}")
        category.setObjectName("CardMuted")
        text.addWidget(category)

        stock_text, stock_name = self._stock_text()
        stock = QLabel(stock_text)
        stock.setObjectName(stock_name)
        text.addWidget(stock)

        composition = QLabel(self.composition or "Состав не указан")
        composition.setObjectName("CardMuted")
        composition.setWordWrap(True)
        composition.setMaximumHeight(46)
        text.addWidget(composition)

        text.addStretch(1)

        variant_row = QHBoxLayout()
        variant_row.setSpacing(6)
        variant_row.addWidget(QLabel("Вариант:"))
        self.variant_box = QComboBox()
        self.variant_box.setMinimumWidth(130)
        for stock_item_id, variant_name, _hex, quantity, price in self._variants:
            suffix = "нет в наличии" if quantity == 0 else f"{quantity} шт."
            self.variant_box.addItem(f"{variant_name} — {suffix}", stock_item_id)
        self.variant_box.currentIndexChanged.connect(self._variant_changed)
        variant_row.addWidget(self.variant_box, 1)

        self.qty_box = QSpinBox()
        self.qty_box.setRange(1, 1)
        self.qty_box.setFixedWidth(64)
        variant_row.addWidget(self.qty_box)
        text.addLayout(variant_row)

        root.addLayout(text, 1)

        right = QVBoxLayout()
        right.setSpacing(6)
        right.setAlignment(Qt.AlignTop | Qt.AlignRight) # type: ignore

        price_row = QHBoxLayout()
        price_row.setSpacing(6)
        self.old_price_label = QLabel()
        self.old_price_label.setObjectName("CardOldPrice")
        price_row.addWidget(self.old_price_label)

        self.price_label = QLabel()
        self.price_label.setObjectName("CardPrice")
        price_row.addWidget(self.price_label)
        right.addLayout(price_row)

        self.badge = QLabel()
        self.badge.setObjectName("DiscountBadge")
        self.badge.setAlignment(Qt.AlignCenter) # type: ignore
        self.badge.hide()
        right.addWidget(self.badge, 0, Qt.AlignRight) # type: ignore

        self.add_button = QPushButton("В корзину")
        self.add_button.setObjectName("AccentButton")
        self.add_button.setCursor(Qt.PointingHandCursor) # type: ignore
        self.add_button.clicked.connect(self._add_clicked)
        right.addWidget(self.add_button)

        details = QPushButton("Подробнее")
        details.clicked.connect(lambda: self.details_requested.emit(self.product_id))
        right.addWidget(details)

        right.addStretch(1)
        root.addLayout(right, 0)

        self._update_price()

    def _stock_text(self) -> tuple[str, str]:
        if self.total_quantity == 0:
            return "Нет в наличии", "StockNone"
        if self.total_quantity <= LOW_STOCK_LIMIT:
            return f"Осталось мало: {self.total_quantity} шт.", "StockLow"
        return f"В наличии: {self.total_quantity} шт.", "StockOk"

    def _apply_highlight(self) -> None:
        """Голубая карточка при нулевом остатке, красная — при остатке 1..3."""
        color = None
        if self.total_quantity == 0:
            color = COLOR_OUT_OF_STOCK
        elif self.total_quantity <= LOW_STOCK_LIMIT:
            color = COLOR_LOW_STOCK
        if color:
            self.setStyleSheet(
                f"#ProductCard {{ background-color: {color};"
                f" border: 1px solid #B9CFD8; }}"
            )

    def _update_price(self) -> None:
        if self.discount_percent and self.discount_percent > 0:
            self.old_price_label.setText(money(self.base_price))
            self.old_price_label.setStyleSheet(
                "color: #C0392B; text-decoration: line-through;"
            )
            self.price_label.setText(money(self.price))
            self.badge.setText(f"−{self.discount_percent}%")
            self.badge.show()
            if self.discount_percent > 15:
                self.price_label.setStyleSheet(
                    f"color: {COLOR_DISCOUNT}; font-weight: bold; font-size: 14pt;"
                )
        else:
            self.old_price_label.clear()
            self.price_label.setText(f"от {money(self.price)}")
            self.badge.hide()

    def _variant_changed(self) -> None:
        stock_item_id = self.variant_box.currentData()
        for sid, _name, _hex, quantity, _price in self._variants:
            if sid == stock_item_id:
                self.qty_box.setRange(1, max(1, quantity))
                self.add_button.setEnabled(
                    quantity > 0 and not self._guest
                )
                self.add_button.setText(
                    "В корзину" if quantity > 0 else "Недоступно"
                )
                break

    def _add_clicked(self) -> None:
        stock_item_id = self.variant_box.currentData()
        if stock_item_id is None:
            return
        self.add_requested.emit(int(stock_item_id), int(self.qty_box.value()))


class StatCard(QFrame):
    """Небольшая карточка со значением (для главного экрана)."""

    def __init__(self, title: str, value: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ProductCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        value_label = QLabel(value)
        value_label.setStyleSheet("font-size: 22pt; font-weight: bold; color: #123B3A;")
        layout.addWidget(value_label)
        title_label = QLabel(title)
        title_label.setObjectName("CardMuted")
        layout.addWidget(title_label)
