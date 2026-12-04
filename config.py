from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RESOURCES_DIR = BASE_DIR / "resources"
IMAGES_DIR = RESOURCES_DIR / "Images"

DB_CONFIG = {
    "host": os.environ.get("UP11_DB_HOST", "localhost"),
    "port": int(os.environ.get("UP11_DB_PORT", "5432")),
    "dbname": os.environ.get("UP11_DB_NAME", "esports_db"),
    "user": os.environ.get("UP11_DB_USER", "postgres"),
    "password": os.environ.get("UP11_DB_PASSWORD", "123"),
}

APP_NAME = "Мир киберспорта"
APP_VERSION = "1.0.0"
ORG_NAME = "УП.11"

COLOR_BG = "#FFFFFF"
COLOR_BG_ALT = "#D2F6E7"
COLOR_ACCENT = "#70B2AF"
COLOR_TEXT = "#000000"
COLOR_MUTED = "#5A6B7B"
COLOR_LOW_STOCK = "#FF8080"    
COLOR_OUT_OF_STOCK = "#ADD8E6"   
COLOR_DISCOUNT = "#2E8B57"       

DISCOUNT_THRESHOLD = 15          
LOW_STOCK_LIMIT = 3             

FONT_FAMILY = "Calibri"
FONT_SIZE = 11

LOGO_PATH = RESOURCES_DIR / "logo.png"
ICON_PATH = RESOURCES_DIR / "icon.ico"
PLACEHOLDER_PATH = RESOURCES_DIR / "picture.png"


def image_path(file_name: str | None) -> Path:
    """Путь к изображению товара; при отсутствии — заглушка picture.png."""
    if file_name:
        candidate = IMAGES_DIR / file_name
        if candidate.exists():
            return candidate
    return PLACEHOLDER_PATH


def money(value) -> str:
    """Сумма в рублях с двумя знаками: 1 490,00 ₽."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    text = f"{number:,.2f}".replace(",", " ").replace(".", ",")
    return f"{text} ₽"


def format_date(value) -> str:
    """Дата в формате ДД.ММ.ГГГГ."""
    if value is None:
        return "—"
    if hasattr(value, "strftime"):
        return value.strftime("%d.%m.%Y")
    return str(value)
