from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from config import money
from database import DatabaseError


class CartPage(QWidget):
    """Корзина текущего пользователя (хранится в памяти)."""

    order_created = Signal(int)
    status_message = Signal(str)

    def __init__(self, db, user: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._user = user
        self._items: dict[int, dict] = {}
        self._build()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        title = QLabel("Корзина")
        title.setStyleSheet("font-size: 15pt; font-weight: bold;")
        root.addWidget(title)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Товар", "Вариант", "Цена", "Количество", "Сумма", ""]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows) # type: ignore
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers) # type: ignore
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch) # type: ignore
        for column in range(1, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents) # type: ignore
        root.addWidget(self.table, 1)

        bottom = QHBoxLayout()
        self.total_label = QLabel("Итого: 0,00 ₽")
        self.total_label.setStyleSheet("font-size: 16pt; font-weight: bold;")
        bottom.addWidget(self.total_label)
        bottom.addStretch(1)

        clear_button = QPushButton("Очистить")
        clear_button.clicked.connect(self.clear)
        bottom.addWidget(clear_button)

        self.checkout_button = QPushButton("Оформить заказ")
        self.checkout_button.setObjectName("AccentButton")
        self.checkout_button.clicked.connect(self.checkout)
        bottom.addWidget(self.checkout_button)
        root.addLayout(bottom)

    def add_item(self, stock_item_id: int, quantity: int = 1) -> None:
        row = self._db.fetch_one(
            """SELECT p.name, p.manufacturer, v.name, si.price,
                      si.quantity, p.discount_percent
               FROM stock_items si
               JOIN products p ON p.product_id = si.product_id
               JOIN variants v ON v.variant_id = si.variant_id
               WHERE si.stock_item_id = %s""",
            (stock_item_id,),
        )
        if not row:
            QMessageBox.warning(self, "Ошибка", "Позиция не найдена.")
            return
        name, manufacturer, variant, price, stock, discount = row
        if stock <= 0:
            QMessageBox.warning(self, "Нет в наличии",
                                f"«{name}» ({variant}) отсутствует на складе.")
            return

        item = self._items.get(stock_item_id)
        current = item["quantity"] if item else 0
        new_quantity = min(current + quantity, stock)
        if item and new_quantity == current:
            QMessageBox.information(
                self, "Остаток",
                f"«{name}» ({variant}): доступно только {stock} шт."
            )
            return

        final_price = float(price) * (100 - discount) / 100
        self._items[stock_item_id] = {
            "name": name,
            "manufacturer": manufacturer,
            "variant": variant,
            "price": final_price,
            "stock": stock,
            "quantity": new_quantity,
        }
        self.refresh()
        self.status_message.emit(f"В корзину добавлено: {name} ({variant})")

    def remove_item(self, stock_item_id: int) -> None:
        self._items.pop(stock_item_id, None)
        self.refresh()

    def clear(self) -> None:
        if self._items and QMessageBox.question(
            self, "Очистка корзины", "Удалить все позиции из корзины?"
        ) != QMessageBox.Yes: # type: ignore
            return
        self._items.clear()
        self.refresh()

    def total(self) -> float:
        return sum(item["price"] * item["quantity"] for item in self._items.values())

    def refresh(self) -> None:
        self.table.setRowCount(0)
        for stock_item_id, item in list(self._items.items()):
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(
                f"{item['manufacturer']} | {item['name']}"))
            self.table.setItem(row, 1, QTableWidgetItem(item["variant"]))
            self.table.setItem(row, 2, QTableWidgetItem(money(item["price"])))
            self.table.setItem(row, 4, QTableWidgetItem(
                money(item["price"] * item["quantity"])))

            spin = QSpinBox()
            spin.setRange(1, item["stock"])
            spin.setValue(item["quantity"])
            spin.valueChanged.connect(
                lambda value, sid=stock_item_id: self._set_quantity(sid, value)
            )
            self.table.setCellWidget(row, 3, spin)

            remove = QPushButton("Удалить")
            remove.clicked.connect(
                lambda _=False, sid=stock_item_id: self.remove_item(sid)
            )
            self.table.setCellWidget(row, 5, remove)

        self.total_label.setText(f"Итого: {money(self.total())}")
        self.checkout_button.setEnabled(bool(self._items))

    def _set_quantity(self, stock_item_id: int, value: int) -> None:
        if stock_item_id in self._items:
            self._items[stock_item_id]["quantity"] = value
            self.refresh()

    def checkout(self) -> None:
        if not self._items:
            return
        answer = QMessageBox.question(
            self, "Подтверждение заказа",
            f"Оформить заказ на сумму {money(self.total())}?\n"
            f"Позиций: {len(self._items)}",
        )
        if answer != QMessageBox.Yes: # type: ignore
            return
        try:
            order_id = self._db.create_order(
                self._user["user_id"],
                [(sid, item["quantity"]) for sid, item in self._items.items()],
            )
        except DatabaseError as error:
            QMessageBox.warning(self, "Не удалось оформить заказ", str(error))
            return
        except Exception as error:                   
            QMessageBox.critical(self, "Ошибка", f"Ошибка базы данных: {error}")
            return

        self._items.clear()
        self.refresh()
        QMessageBox.information(
            self, "Заказ оформлен",
            f"Заказ № {order_id} успешно создан.\n"
            f"Остатки на складе обновлены."
        )
        self.order_created.emit(order_id)
