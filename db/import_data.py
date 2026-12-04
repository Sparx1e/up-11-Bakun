from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent

DB_NAME = os.environ.get("UP11_DB_NAME", "esports_db")
DB_HOST = os.environ.get("UP11_DB_HOST", "localhost")
DB_PORT = int(os.environ.get("UP11_DB_PORT", "5432"))
DB_USER = os.environ.get("UP11_DB_USER", "postgres")
DB_PASSWORD = os.environ.get("UP11_DB_PASSWORD", "123")

ROLE_CODES = {
    "Администратор": "admin",
    "Менеджер": "manager",
    "Авторизованный пользователь": "client",
    "Клиент": "client",
}

VARIANT_COLORS = {
    "Чёрный": "#1E1E1E",
    "Белый": "#FFFFFF",
    "Красный": "#C0392B",
}

DEMO_DISCOUNTS = {
    "Мышь Strike": 25,
    "Клавиатура Key": 20,
    "Гарнитура Focus": 30,
    "Коврик Pro": 15,
}


def read_csv(name: str) -> list[dict]:
    path = BASE_DIR / name
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def connect(dbname: str = DB_NAME, autocommit: bool = False):
    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=dbname,
        user=DB_USER, password=DB_PASSWORD, connect_timeout=10,
    )
    conn.autocommit = autocommit
    return conn


def recreate_database() -> None:
    """Удаляет и создаёт базу данных проекта."""
    conn = connect("postgres", autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()", (DB_NAME,)
            )
            cur.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(DB_NAME)))
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB_NAME)))
    finally:
        conn.close()


def apply_schema() -> None:
    sql_text = (BASE_DIR / "schema.sql").read_text(encoding="utf-8")
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()
    finally:
        conn.close()


def import_reference_data(cur) -> dict[str, int]:
    """Роли, пользователи, категории, подкатегории, варианты."""
    roles = [
        ("Администратор", "admin"),
        ("Менеджер", "manager"),
        ("Авторизованный пользователь", "client"),
    ]
    execute_values(cur, "INSERT INTO roles (name, code) VALUES %s", roles)

    cur.execute("SELECT name, role_id FROM roles")
    role_ids = dict(cur.fetchall())

    users = []
    for row in read_csv("Users_import.csv"):
        users.append((
            row["Фамилия"].strip(),
            row["Имя"].strip(),
            (row["Отчество"] or "").strip() or None,
            row["Логин"].strip(),
            role_ids[row["Роль"].strip()],
        ))
    execute_values(
        cur,
        "INSERT INTO users (last_name, first_name, middle_name, login, role_id) VALUES %s",
        users,
    )

    cat_names, sub_pairs = [], set()
    for row in read_csv("Products_import.csv"):
        cat_names.append(row["Категория"].strip())
        sub_pairs.add((row["Категория"].strip(), row["Подкатегория"].strip()))
    execute_values(cur, "INSERT INTO categories (name) VALUES %s",
                   [(c,) for c in dict.fromkeys(cat_names)])
    cur.execute("SELECT name, category_id FROM categories")
    cat_ids = dict(cur.fetchall())
    execute_values(
        cur,
        "INSERT INTO subcategories (category_id, name) VALUES %s",
        [(cat_ids[c], s) for c, s in sorted(sub_pairs)],
    )

    variants = [(v, VARIANT_COLORS.get(v, "#000000"))
                for v in (r["Вариант исполнения"].strip()
                          for r in read_csv("Variants_import.csv"))]
    execute_values(cur, "INSERT INTO variants (name, hex_code) VALUES %s", variants)

    return {"users": len(users), "categories": len(set(cat_names)),
            "subcategories": len(sub_pairs), "variants": len(variants)}


def import_products(cur, discounts: bool = True) -> dict[str, int]:
    cur.execute("SELECT name, category_id FROM categories")
    cat_ids = dict(cur.fetchall())
    cur.execute("SELECT category_id, name, subcategory_id FROM subcategories")
    sub_ids = {(c, n): s for c, n, s in cur.fetchall()}

    products = []
    for row in read_csv("Products_import.csv"):
        name = row["Наименование товара"].strip()
        cat = row["Категория"].strip()
        discount = DEMO_DISCOUNTS.get(name, 0) if discounts else 0
        products.append((
            cat_ids[cat],
            sub_ids[(cat_ids[cat], row["Подкатегория"].strip())],
            name,
            row["Производство"].strip(),
            row["Описание"].strip(),
            row["Состав"].strip(),
            row["Изображение"].strip() or None,
            float(row["Цена"]),
            discount,
        ))
    execute_values(
        cur,
        """INSERT INTO products
           (category_id, subcategory_id, name, manufacturer, description,
            composition, image_path, base_price, discount_percent)
           VALUES %s""",
        products,
    )

    cur.execute("SELECT name, manufacturer, product_id FROM products")
    product_ids = {(n, m): i for n, m, i in cur.fetchall()}
    cur.execute("SELECT name, variant_id FROM variants")
    variant_ids = dict(cur.fetchall())

    stock = []
    for row in read_csv("Stock_Items_import.csv"):
        key = (row["Наименование товара"].strip(), row["Производство"].strip())
        stock.append((
            product_ids[key],
            variant_ids[row["Вариант исполнения"].strip()],
            int(row["Количество доступное для заказа"]),
            float(row["Цена варианта"]),
        ))
    execute_values(
        cur,
        "INSERT INTO stock_items (product_id, variant_id, quantity, price) VALUES %s",
        stock,
    )
    return {"products": len(products), "stock_items": len(stock)}


def import_orders(cur) -> dict[str, int]:
    cur.execute("SELECT login, user_id FROM users")
    user_ids = dict(cur.fetchall())
    cur.execute("SELECT last_name || ' ' || first_name || COALESCE(' ' || middle_name, ''), user_id FROM users")
    user_by_fio = {fio.strip(): uid for fio, uid in cur.fetchall()}

    cur.execute("""SELECT p.name, p.manufacturer, v.name, si.stock_item_id
                   FROM stock_items si
                   JOIN products p ON p.product_id = si.product_id
                   JOIN variants v ON v.variant_id = si.variant_id""")
    stock_ids = {(p, m, v): sid for p, m, v, sid in cur.fetchall()}

    rows = read_csv("Orders_import.csv")
    grouped: dict[int, dict] = {}
    for row in rows:
        number = int(row["Номер заказа"])
        fio = row["ФИО"].strip()
        grouped.setdefault(number, {
            "date": row["Дата заказа"].strip(),
            "fio": fio,
            "user_id": user_by_fio[fio],
            "items": [],
        })["items"].append(row)

    for number, order in sorted(grouped.items()):
        cur.execute(
            "INSERT INTO orders (order_id, order_date, user_id) VALUES (%s, %s, %s)",
            (number, order["date"], order["user_id"]),
        )
        items = []
        for row in order["items"]:
            key = (row["Наименование товара"].strip(),
                   row["Производство"].strip(),
                   row["Вариант исполнения"].strip())
            items.append((
                number,
                stock_ids[key],
                int(row["Количество"]),
                float(row["Цена за единицу"]),
            ))
        execute_values(
            cur,
            "INSERT INTO order_items (order_id, stock_item_id, quantity, unit_price) VALUES %s",
            items,
        )

    cur.execute("SELECT setval('orders_order_id_seq', (SELECT MAX(order_id) FROM orders))")
    return {"orders": len(grouped), "order_items": len(rows)}


def verify() -> None:
    checks = [
        ("Товары (модели)", "SELECT COUNT(*) FROM products", 31),
        ("Товарные позиции", "SELECT COUNT(*) FROM stock_items", 93),
        ("Пользователи", "SELECT COUNT(*) FROM users", 20),
        ("Заказы", "SELECT COUNT(*) FROM orders", 15),
        ("Строки заказов", "SELECT COUNT(*) FROM order_items", 30),
        ("Категории", "SELECT COUNT(*) FROM categories", 4),
    ]
    conn = connect()
    try:
        with conn.cursor() as cur:
            print("\nПроверка импорта")
            print("-" * 52)
            for title, query, expected in checks:
                cur.execute(query)
                actual = cur.fetchone()[0] # type: ignore
                mark = "OK " if actual == expected else "!! "
                print(f"{mark}{title:24} {actual:>4}  (ожидалось {expected})")

            cur.execute("""SELECT p.name, SUM(si.quantity)
                           FROM products p JOIN stock_items si USING (product_id)
                           WHERE p.name IN ('Коврик Line','Коврик Aim','Коврик Pro','Коврик Focus')
                           GROUP BY p.name ORDER BY p.name""")
            totals = cur.fetchall()
            print("-" * 52)
            print("Остатки последних моделей:",
                  ", ".join(f"{n} = {q}" for n, q in totals))

            cur.execute("""SELECT SUM(oi.quantity * oi.unit_price)
                           FROM order_items oi""")
            print(f"Сумма всех заказов: {cur.fetchone()[0]:,.2f} руб.".replace(",", " ")) # type: ignore

            cur.execute("""SELECT COUNT(*) FROM users WHERE login = 'admin'""")
            print("Логин admin:", "найден" if cur.fetchone()[0] else "НЕ найден") # type: ignore
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Импорт данных «Мир киберспорта»")
    parser.add_argument("--keep", action="store_true", help="не пересоздавать БД")
    parser.add_argument("--no-discount", action="store_true", help="без демо-акций")
    args = parser.parse_args(argv)

    if not args.keep:
        print(f"Пересоздание базы данных {DB_NAME} ...")
        recreate_database()
    apply_schema()
    print("Схема создана.")

    conn = connect()
    try:
        with conn.cursor() as cur:
            stats = {}
            stats.update(import_reference_data(cur))
            stats.update(import_products(cur, discounts=not args.no_discount))
            stats.update(import_orders(cur))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("Импорт завершён:", ", ".join(f"{k}={v}" for k, v in stats.items()))
    verify()
    return 0


if __name__ == "__main__":
    sys.exit(main())
