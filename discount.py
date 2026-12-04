from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from database import Database

DISCOUNT_RATE = Decimal("0.25") 
DISCOUNT_THRESHOLD = 15 


def _to_decimal(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def quantize(value) -> Decimal:
    """Округление денежной суммы до копеек."""
    return _to_decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_price(product_id: int, base_price, db: Database | None = None) -> Decimal:
    """
    Возвращает цену товара с учётом правила «нет заказов за месяц --> −25 %».

    product_id — идентификатор модели;
    base_price — базовая цена (NUMERIC);
    db         — необязательный экземпляр Database (иначе создаётся свой).
    """
    base = quantize(base_price)
    own_db = db is None
    db = db or Database()
    try:
        row = db.fetch_one(
            """SELECT COUNT(*)
               FROM order_items oi
               JOIN orders o ON o.order_id = oi.order_id
               JOIN stock_items si ON si.stock_item_id = oi.stock_item_id
               WHERE si.product_id = %s
                 AND o.order_date >= CURRENT_DATE - INTERVAL '1 month'""",
            (product_id,),
        )
        orders_count = row[0] if row else 0
        if orders_count == 0:
            return quantize(base * (1 - DISCOUNT_RATE))
        return base
    finally:
        if own_db:
            pass

def calculate_discount(old_price, new_price) -> Decimal:
    """Скидка в процентах: (старая − новая) / старая × 100."""
    old = _to_decimal(old_price)
    new = _to_decimal(new_price)
    if old == 0:
        return Decimal("0")
    return ((old - new) / old * 100).quantize(Decimal("0.01"))


def price_with_discount(base_price, discount_percent) -> Decimal:
    """Цена после скидки, заданной в процентах."""
    base = _to_decimal(base_price)
    percent = _to_decimal(discount_percent)
    return quantize(base * (1 - percent / 100))


if __name__ == "__main__":
    demo = Database()
    print("Проверка алгоритма расчёта цены (скидка 25 % при отсутствии заказов):")
    for product_id, name, base_price in demo.fetch_all(
        "SELECT product_id, name, base_price FROM products ORDER BY product_id LIMIT 8"
    ):
        price = calculate_price(product_id, base_price, demo)
        discount = calculate_discount(base_price, price)
        print(f"  {product_id:>2}  {name:<20} {base_price:>9} → {price:>9}  "
              f"(скидка {discount} %)")
