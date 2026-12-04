from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from decimal import Decimal

import psycopg2
from psycopg2 import pool, extras

from config import DB_CONFIG


class DatabaseError(RuntimeError):
    """Ошибка уровня бизнес-логики (показывается пользователю)."""


class Database:
    """Пул соединений и методы работы с данными."""

    _pool: pool.ThreadedConnectionPool | None = None

    def __init__(self, config: dict | None = None) -> None:
        self.config = dict(config or DB_CONFIG)
        if Database._pool is None:
            Database._pool = pool.ThreadedConnectionPool(
                minconn=1, maxconn=6, **self.config
            )

    @classmethod
    def close_pool(cls) -> None:
        if cls._pool is not None:
            cls._pool.closeall()
            cls._pool = None

    @contextmanager
    def connection(self):
        """Соединение из пула с автоматическим возвратом."""
        if Database._pool is None:
            Database._pool = pool.ThreadedConnectionPool(
                minconn=1, maxconn=6, **self.config
            )
        conn = Database._pool.getconn()
        try:
            yield conn
        finally:
            Database._pool.putconn(conn)

    def fetch_all(self, query: str, params=None) -> list[tuple]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def fetch_one(self, query: str, params=None):
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchone()

    def authenticate(self, login: str) -> dict | None:
        """Вход по логину без пароля. Возвращает пользователя или None."""
        row = self.fetch_one(
            """SELECT u.user_id, u.last_name, u.first_name, u.middle_name,
                      u.login, r.name AS role, r.code AS role_code
               FROM users u
               JOIN roles r ON r.role_id = u.role_id
               WHERE lower(u.login) = lower(%s)""",
            (login.strip(),),
        )
        if not row:
            return None
        return {
            "user_id": row[0],
            "last_name": row[1],
            "first_name": row[2],
            "middle_name": row[3],
            "login": row[4],
            "role": row[5],
            "role_code": row[6],
            "full_name": " ".join(filter(None, (row[1], row[2], row[3]))),
        }

    def get_clients(self) -> list[tuple]:
        return self.fetch_all(
            """SELECT u.user_id,
                      u.last_name || ' ' || u.first_name ||
                      COALESCE(' ' || u.middle_name, '')
               FROM users u JOIN roles r USING (role_id)
               WHERE r.code = 'client'
               ORDER BY u.last_name, u.first_name"""
        )

    def get_categories(self) -> list[tuple]:
        return self.fetch_all("SELECT category_id, name FROM categories ORDER BY name")

    SORT_OPTIONS = {
        "name": "name ASC",
        "price_asc": "price ASC, name ASC",
        "price_desc": "price DESC, name ASC",
        "stock_desc": "total_quantity DESC, name ASC",
    }

    def get_products(self, search: str = "", category: str | None = None,
                     sort: str = "name") -> list[tuple]:
        """Каталог: поиск + фильтр категории + сортировка (совместно)."""
        order = self.SORT_OPTIONS.get(sort, self.SORT_OPTIONS["name"])
        query = f"""
            SELECT product_id, name, category, subcategory, manufacturer,
                   description, composition, image_path, base_price,
                   discount_percent, price, total_quantity
            FROM v_products
            WHERE (%(search)s = '' OR name ILIKE %(pattern)s)
              AND (%(category)s IS NULL OR category = %(category)s)
            ORDER BY {order}
        """
        params = {
            "search": search.strip(),
            "pattern": f"%{search.strip()}%",
            "category": category,
        }
        return self.fetch_all(query, params)

    def get_product_variants(self, product_id: int) -> list[tuple]:
        """Варианты исполнения с ценой и остатком."""
        return self.fetch_all(
            """SELECT si.stock_item_id, v.name, v.hex_code,
                      si.quantity, si.price
               FROM stock_items si
               JOIN variants v ON v.variant_id = si.variant_id
               WHERE si.product_id = %s
               ORDER BY v.variant_id""",
            (product_id,),
        )

    def get_available_stock(self, search: str = "") -> list[tuple]:
        """Все позиции с положительным остатком (для добавления в заказ)."""
        return self.fetch_all(
            """SELECT si.stock_item_id, p.name, p.manufacturer, v.name,
                      si.price, si.quantity
               FROM stock_items si
               JOIN products p ON p.product_id = si.product_id
               JOIN variants v ON v.variant_id = si.variant_id
               WHERE si.quantity > 0
                 AND (%s = '' OR p.name ILIKE %s)
               ORDER BY p.name, v.name""",
            (search, f"%{search}%"),
        )

    def create_order(self, user_id: int, items: list[tuple[int, int]]) -> int:
        """
        Атомарно создаёт заказ.

        items: [(stock_item_id, quantity), ...]
        Повторно проверяются остатки и актуальные цены; остаток уменьшается.
        """
        if not items:
            raise DatabaseError("Корзина пуста.")

        merged: dict[int, int] = {}
        for stock_item_id, quantity in items:
            if quantity <= 0:
                raise DatabaseError("Количество должно быть положительным.")
            merged[stock_item_id] = merged.get(stock_item_id, 0) + quantity

        with self.connection() as conn:
            try:
                with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                    ids = list(merged)
                    cur.execute(
                        """SELECT si.stock_item_id, si.quantity, si.price,
                                  p.name, p.discount_percent, v.name AS variant
                           FROM stock_items si
                           JOIN products p ON p.product_id = si.product_id
                           JOIN variants v ON v.variant_id = si.variant_id
                           WHERE si.stock_item_id = ANY(%s)
                           FOR UPDATE""",
                        (ids,),
                    )
                    rows = {r["stock_item_id"]: r for r in cur.fetchall()}
                    if len(rows) != len(ids):
                        raise DatabaseError("Часть позиций не найдена в каталоге.")

                    for stock_item_id, quantity in merged.items():
                        row = rows[stock_item_id]
                        if quantity > row["quantity"]:
                            raise DatabaseError(
                                f"«{row['name']}» ({row['variant']}): "
                                f"доступно только {row['quantity']} шт."
                            )

                    cur.execute(
                        "INSERT INTO orders (order_date, user_id) "
                        "VALUES (CURRENT_DATE, %s) RETURNING order_id",
                        (user_id,),
                    )
                    order_id = cur.fetchone()["order_id"] # type: ignore

                    for stock_item_id, quantity in merged.items():
                        row = rows[stock_item_id]
                        price = (Decimal(row["price"]) *
                                 (Decimal(100 - row["discount_percent"]) / 100)
                                 ).quantize(Decimal("0.01"))
                        cur.execute(
                            """INSERT INTO order_items
                               (order_id, stock_item_id, quantity, unit_price)
                               VALUES (%s, %s, %s, %s)""",
                            (order_id, stock_item_id, quantity, price),
                        )
                        cur.execute(
                            "UPDATE stock_items SET quantity = quantity - %s "
                            "WHERE stock_item_id = %s",
                            (quantity, stock_item_id),
                        )
                conn.commit()
                return order_id
            except Exception:
                conn.rollback()
                raise

    def get_orders(self, user_id: int | None = None) -> list[tuple]:
        """Список заказов; для клиента — только свои."""
        query = """SELECT order_id, order_date, customer, lines_count,
                          items_count, total, user_id
                   FROM v_order_totals
                   WHERE (%s IS NULL OR user_id = %s)
                   ORDER BY order_date DESC, order_id DESC"""
        return self.fetch_all(query, (user_id, user_id))

    def get_order_items(self, order_id: int) -> list[tuple]:
        return self.fetch_all(
            """SELECT oi.order_item_id, p.name, p.manufacturer, v.name,
                      oi.quantity, oi.unit_price,
                      oi.quantity * oi.unit_price AS line_total
               FROM order_items oi
               JOIN stock_items si ON si.stock_item_id = oi.stock_item_id
               JOIN products p ON p.product_id = si.product_id
               JOIN variants v ON v.variant_id = si.variant_id
               WHERE oi.order_id = %s
               ORDER BY oi.order_item_id""",
            (order_id,),
        )

    def delete_order(self, order_id: int) -> None:
        """Удаляет заказ и возвращает зарезервированный остаток."""
        with self.connection() as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """UPDATE stock_items si
                           SET quantity = si.quantity + oi.quantity
                           FROM order_items oi
                           WHERE oi.order_id = %s
                             AND oi.stock_item_id = si.stock_item_id""",
                        (order_id,),
                    )
                    cur.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
                    if cur.rowcount == 0:
                        raise DatabaseError("Заказ не найден.")
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def delete_order_item(self, order_item_id: int) -> bool:
        """
        Удаляет строку заказа и возвращает остаток.
        Возвращает True, если строк больше не осталось.
        """
        with self.connection() as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        """SELECT oi.order_id, oi.stock_item_id, oi.quantity
                           FROM order_items oi WHERE oi.order_item_id = %s""",
                        (order_item_id,),
                    )
                    row = cur.fetchone()
                    if not row:
                        raise DatabaseError("Строка заказа не найдена.")
                    order_id, stock_item_id, quantity = row
                    cur.execute(
                        "UPDATE stock_items SET quantity = quantity + %s "
                        "WHERE stock_item_id = %s",
                        (quantity, stock_item_id),
                    )
                    cur.execute(
                        "DELETE FROM order_items WHERE order_item_id = %s",
                        (order_item_id,),
                    )
                    cur.execute(
                        "SELECT COUNT(*) FROM order_items WHERE order_id = %s",
                        (order_id,),
                    )
                    empty = cur.fetchone()[0] == 0 # type: ignore
                conn.commit()
                return empty
            except Exception:
                conn.rollback()
                raise

    def update_order_date(self, order_id: int, new_date: date) -> None:
        with self.connection() as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        "UPDATE orders SET order_date = %s WHERE order_id = %s",
                        (new_date, order_id),
                    )
                    if cur.rowcount == 0:
                        raise DatabaseError("Заказ не найден.")
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def get_statistics(self) -> dict:
        row = self.fetch_one(
            """SELECT (SELECT COUNT(*) FROM products),
                      (SELECT COUNT(*) FROM stock_items),
                      (SELECT COUNT(*) FROM users),
                      (SELECT COUNT(*) FROM orders),
                      (SELECT COUNT(*) FROM order_items),
                      (SELECT COALESCE(SUM(quantity), 0) FROM stock_items),
                      (SELECT COALESCE(SUM(quantity * unit_price), 0) FROM order_items)"""
        )
        keys = ("products", "stock_items", "users", "orders",
                "order_items", "stock_total", "orders_total")
        return dict(zip(keys, row)) # type: ignore
