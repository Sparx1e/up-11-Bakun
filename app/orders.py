from __future__ import annotations

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit,
                               QDialog, QDialogButtonBox, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from config import format_date, money
from database import DatabaseError


class OrderDetailsDialog(QDialog):
    """Состав заказа; администратор может удалять строки."""

    changed = Signal()

    def __init__(self, db, order_id: int, can_edit: bool,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._order_id = order_id
        self._can_edit = can_edit
        self.setWindowTitle(f"Состав заказа № {order_id}")
        self.resize(820, 480)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)

        header = db.fetch_one(
            "SELECT order_date, customer, total FROM v_order_totals WHERE order_id = %s",
            (order_id,),
        )
        info = QLabel(
            f"Заказ № {order_id} · {format_date(header[0])} · {header[1]} · "
            f"итого {money(header[2])}"
        )
        info.setStyleSheet("font-size: 12pt; font-weight: bold;")
        root.addWidget(info)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Модель", "Производство", "Вариант", "Кол-во", "Цена", "Сумма"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers) # type: ignore
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows) # type: ignore
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.Stretch) # type: ignore
        for column in range(1, 6):
            header_view.setSectionResizeMode(column, QHeaderView.ResizeToContents) # type: ignore
        root.addWidget(self.table, 1)

        self.reload_items()

        buttons = QDialogButtonBox()
        if can_edit:
            delete_line = QPushButton("Удалить строку")
            delete_line.setObjectName("DangerButton")
            delete_line.clicked.connect(self._delete_line)
            buttons.addButton(delete_line, QDialogButtonBox.ActionRole) # type: ignore
        close_button = buttons.addButton("Закрыть", QDialogButtonBox.RejectRole) # type: ignore
        close_button.clicked.connect(self.accept)
        root.addWidget(buttons)

    def reload_items(self) -> None:
        items = self._db.get_order_items(self._order_id)
        self.table.setRowCount(0)
        for item in items:
            item_id, name, manufacturer, variant, quantity, price, total = item
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [name, manufacturer, variant, str(quantity),
                      money(price), money(total)]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column >= 3:
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter) # type: ignore
                if column == 0:
                    cell.setData(Qt.UserRole, item_id) # type: ignore
                self.table.setItem(row, column, cell)

    def _delete_line(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Строка", "Выберите строку заказа.")
            return
        item_id = self.table.item(row, 0).data(Qt.UserRole) # type: ignore
        if QMessageBox.question(
            self, "Удаление строки",
            "Удалить строку заказа? Количество вернётся на склад."
        ) != QMessageBox.Yes: # type: ignore
            return
        try:
            empty = self._db.delete_order_item(item_id)
        except DatabaseError as error:
            QMessageBox.warning(self, "Ошибка", str(error))
            return

        if empty:
            if QMessageBox.question(
                self, "Последняя строка",
                "В заказе не осталось строк. Удалить заказ целиком?"
            ) == QMessageBox.Yes: # type: ignore
                try:
                    self._db.delete_order(self._order_id)
                except DatabaseError as error:
                    QMessageBox.warning(self, "Ошибка", str(error))
                    return
                self.changed.emit()
                self.accept()
                return
        self.reload_items()
        self.changed.emit()


class AddOrderDialog(QDialog):
    """Создание заказа менеджером или администратором."""

    created = Signal(int)

    def __init__(self, db, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._draft: dict[int, dict] = {}
        self.setWindowTitle("Новый заказ")
        self.resize(900, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(8)

        client_row = QHBoxLayout()
        client_row.addWidget(QLabel("Клиент:"))
        self.client_box = QComboBox()
        for user_id, full_name in db.get_clients():
            self.client_box.addItem(full_name, user_id)
        client_row.addWidget(self.client_box, 1)
        root.addLayout(client_row)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск позиции по наименованию...")
        self.search_edit.textChanged.connect(self._load_stock)
        search_row.addWidget(self.search_edit, 1)
        root.addLayout(search_row)

        self.stock_table = QTableWidget(0, 5)
        self.stock_table.setHorizontalHeaderLabels(
            ["Модель", "Производство", "Вариант", "Цена", "Остаток"]
        )
        self.stock_table.verticalHeader().setVisible(False)
        self.stock_table.setEditTriggers(QAbstractItemView.NoEditTriggers) # type: ignore
        self.stock_table.setSelectionBehavior(QAbstractItemView.SelectRows) # type: ignore
        self.stock_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch) # type: ignore
        root.addWidget(self.stock_table, 2)

        add_row = QHBoxLayout()
        add_row.addWidget(QLabel("Количество:"))
        self.qty_box = QSpinBox()
        self.qty_box.setRange(1, 999)
        add_row.addWidget(self.qty_box)
        add_button = QPushButton("Добавить позицию")
        add_button.clicked.connect(self._add_position)
        add_row.addWidget(add_button)
        add_row.addStretch(1)
        root.addLayout(add_row)

        self.draft_table = QTableWidget(0, 3)
        self.draft_table.setHorizontalHeaderLabels(["Позиция", "Кол-во", "Сумма"])
        self.draft_table.verticalHeader().setVisible(False)
        self.draft_table.setEditTriggers(QAbstractItemView.NoEditTriggers) # type: ignore
        self.draft_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch) # type: ignore
        root.addWidget(self.draft_table, 2)

        bottom = QHBoxLayout()
        self.total_label = QLabel("Итого: 0,00 ₽")
        self.total_label.setStyleSheet("font-size: 14pt; font-weight: bold;")
        bottom.addWidget(self.total_label)
        bottom.addStretch(1)
        create_button = QPushButton("Создать заказ")
        create_button.setObjectName("AccentButton")
        create_button.clicked.connect(self._create)
        bottom.addWidget(create_button)
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        bottom.addWidget(cancel)
        root.addLayout(bottom)

        self._load_stock()

    def _load_stock(self) -> None:
        rows = self._db.get_available_stock(self.search_edit.text())
        self.stock_table.setRowCount(0)
        for row in rows:
            stock_item_id, name, manufacturer, variant, price, quantity = row
            index = self.stock_table.rowCount()
            self.stock_table.insertRow(index)
            values = [name, manufacturer, variant, money(price), str(quantity)]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(Qt.UserRole, (stock_item_id, price, quantity, # type: ignore
                                               f"{name} ({variant})"))
                self.stock_table.setItem(index, column, cell)

    def _add_position(self) -> None:
        row = self.stock_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Позиция", "Выберите позицию из списка.")
            return
        stock_item_id, price, stock, label = self.stock_table.item(row, 0).data(Qt.UserRole) # type: ignore
        quantity = self.qty_box.value()
        current = self._draft.get(stock_item_id, {}).get("quantity", 0)
        if current + quantity > stock:
            QMessageBox.warning(
                self, "Остаток",
                f"Доступно только {stock} шт. (уже добавлено {current})."
            )
            return
        self._draft[stock_item_id] = {
            "label": label,
            "price": float(price),
            "quantity": current + quantity,
        }
        self._refresh_draft()

    def _refresh_draft(self) -> None:
        self.draft_table.setRowCount(0)
        total = 0.0
        for stock_item_id, item in self._draft.items():
            row = self.draft_table.rowCount()
            self.draft_table.insertRow(row)
            self.draft_table.setItem(row, 0, QTableWidgetItem(item["label"]))
            self.draft_table.setItem(row, 1, QTableWidgetItem(str(item["quantity"])))
            line = item["price"] * item["quantity"]
            total += line
            self.draft_table.setItem(row, 2, QTableWidgetItem(money(line)))
        self.total_label.setText(f"Итого: {money(total)}")

    def _create(self) -> None:
        if not self._draft:
            QMessageBox.information(self, "Заказ", "Добавьте хотя бы одну позицию.")
            return
        try:
            order_id = self._db.create_order(
                self.client_box.currentData(),
                [(sid, item["quantity"]) for sid, item in self._draft.items()],
            )
        except DatabaseError as error:
            QMessageBox.warning(self, "Не удалось создать заказ", str(error))
            return
        except Exception as error:                    # noqa: BLE001
            QMessageBox.critical(self, "Ошибка", str(error))
            return
        self.created.emit(order_id)
        self.accept()


class OrdersPage(QWidget):
    """Список заказов с ролевыми ограничениями."""

    status_message = Signal(str)
    data_changed = Signal()

    def __init__(self, db, user: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._db = db
        self._user = user
        self._role = user["role_code"]
        self._build()
        self.reload()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        top = QHBoxLayout()
        title = QLabel("Заказы" if self._role != "client" else "Мои заказы")
        title.setStyleSheet("font-size: 15pt; font-weight: bold;")
        top.addWidget(title)
        top.addStretch(1)

        details = QPushButton("Состав заказа")
        details.clicked.connect(self._show_details)
        top.addWidget(details)

        if self._role in ("manager", "admin"):
            add = QPushButton("Добавить заказ")
            add.setObjectName("AccentButton")
            add.clicked.connect(self._add_order)
            top.addWidget(add)

            delete = QPushButton("Удалить заказ")
            delete.setObjectName("DangerButton")
            delete.clicked.connect(self._delete_order)
            top.addWidget(delete)

        if self._role == "admin":
            change_date = QPushButton("Изменить дату")
            change_date.clicked.connect(self._change_date)
            top.addWidget(change_date)

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.reload)
        top.addWidget(refresh)
        root.addLayout(top)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["№", "Дата", "Клиент", "Позиций", "Сумма"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers) # type: ignore
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows) # type: ignore
        self.table.doubleClicked.connect(self._show_details)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.Stretch) # type: ignore
        for column in (0, 1, 3, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents) # type: ignore
        root.addWidget(self.table, 1)

        self.hint = QLabel()
        self.hint.setObjectName("CardMuted")
        root.addWidget(self.hint)

    def set_user(self, user: dict) -> None:
        self._user = user
        self._role = user["role_code"]
        self.reload()

    def reload(self) -> None:
        user_id = None if self._role in ("manager", "admin") else self._user["user_id"]
        orders = self._db.get_orders(user_id)
        self.table.setRowCount(0)
        for order in orders:
            order_id, order_date, customer, lines, items, total, _uid = order
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [str(order_id), format_date(order_date), customer,
                      str(lines), money(total)]
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                if column == 0:
                    cell.setData(Qt.UserRole, order_id) # type: ignore
                if column in (0, 3, 4):
                    cell.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter) # type: ignore
                self.table.setItem(row, column, cell)

        if self._role == "client":
            self.hint.setText(
                "Клиент видит только собственные заказы и не может управлять "
                "общим списком."
            )
        elif self._role == "manager":
            self.hint.setText(
                "Менеджер: просмотр всех заказов, создание и удаление. "
                "Редактирование сохранённого заказа недоступно."
            )
        else:
            self.hint.setText(
                "Администратор: полный доступ, включая изменение даты и "
                "удаление строк заказа."
            )

    def _selected_order(self) -> int | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Заказ", "Выберите заказ в списке.")
            return None
        return int(self.table.item(row, 0).data(Qt.UserRole)) # type: ignore

    def _show_details(self) -> None:
        order_id = self._selected_order()
        if order_id is None:
            return
        dialog = OrderDetailsDialog(
            self._db, order_id, can_edit=(self._role == "admin"), parent=self
        )
        dialog.changed.connect(self.reload)
        dialog.changed.connect(self.data_changed)
        dialog.exec()
        self.reload()

    def _add_order(self) -> None:
        dialog = AddOrderDialog(self._db, self)
        dialog.created.connect(lambda oid: self.status_message.emit(
            f"Создан заказ № {oid}"))
        dialog.created.connect(lambda _oid: self.reload())
        dialog.created.connect(lambda _oid: self.data_changed.emit())
        dialog.exec()
        self.reload()

    def _delete_order(self) -> None:
        order_id = self._selected_order()
        if order_id is None:
            return
        if QMessageBox.question(
            self, "Удаление заказа",
            f"Удалить заказ № {order_id}? Зарезервированное количество "
            f"вернётся на склад."
        ) != QMessageBox.Yes: # type: ignore
            return
        try:
            self._db.delete_order(order_id)
        except DatabaseError as error:
            QMessageBox.warning(self, "Ошибка", str(error))
            return
        self.status_message.emit(f"Заказ № {order_id} удалён")
        self.reload()
        self.data_changed.emit()

    def _change_date(self) -> None:
        order_id = self._selected_order()
        if order_id is None:
            return
        current = self._db.fetch_one(
            "SELECT order_date FROM orders WHERE order_id = %s", (order_id,)
        )[0]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Дата заказа № {order_id}")
        layout = QVBoxLayout(dialog)
        layout.addWidget(QLabel("Новая дата заказа:"))
        date_edit = QDateEdit(QDate(current.year, current.month, current.day))
        date_edit.setCalendarPopup(True)
        date_edit.setDisplayFormat("dd.MM.yyyy")
        layout.addWidget(date_edit)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel) # type: ignore
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() == QDialog.Accepted: # type: ignore
            selected = date_edit.date()
            try:
                self._db.update_order_date(
                    order_id, selected.toPython()
                )
            except DatabaseError as error:
                QMessageBox.warning(self, "Ошибка", str(error))
                return
            self.status_message.emit(f"Дата заказа № {order_id} изменена")
            self.reload()
            self.data_changed.emit()
