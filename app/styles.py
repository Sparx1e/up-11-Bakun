from __future__ import annotations

from config import (COLOR_ACCENT, COLOR_BG, COLOR_BG_ALT, COLOR_DISCOUNT,
                    COLOR_LOW_STOCK, COLOR_MUTED, COLOR_OUT_OF_STOCK)

MAIN_QSS = f"""
* {{
    font-family: "Calibri";
    font-size: 11pt;
    color: #000000;
}}
QWidget {{
    background-color: {COLOR_BG};
}}
QLabel {{
    background: transparent;
}}
QMainWindow, QDialog {{
    background-color: {COLOR_BG};
}}

/* Шапка */
#Header {{
    background-color: {COLOR_BG_ALT};
    border-bottom: 2px solid {COLOR_ACCENT};
}}
#AppTitle {{
    font-size: 16pt;
    font-weight: bold;
    color: #123B3A;
}}
#UserLabel {{
    font-size: 11pt;
    color: {COLOR_MUTED};
}}
#RoleBadge {{
    background-color: {COLOR_ACCENT};
    color: #000000;
    border-radius: 9px;
    padding: 2px 10px;
    font-size: 9pt;
    font-weight: bold;
}}

/* Кнопки */
QPushButton {{
    background-color: #E9F6F1;
    border: 1px solid {COLOR_ACCENT};
    border-radius: 6px;
    padding: 6px 14px;
}}
QPushButton:hover {{
    background-color: {COLOR_BG_ALT};
}}
QPushButton:pressed {{
    background-color: #BFE7DB;
}}
QPushButton:disabled {{
    background-color: #F2F2F2;
    border-color: #CFCFCF;
    color: #8A8A8A;
}}
QPushButton#AccentButton {{
    background-color: {COLOR_ACCENT};
    color: #000000;
    font-weight: bold;
    border: none;
}}
QPushButton#AccentButton:hover {{
    background-color: #5FA3A0;
}}
QPushButton#DangerButton {{
    background-color: #F7DADA;
    border-color: #C0392B;
}}

/* Поля ввода */
QLineEdit, QComboBox, QSpinBox, QDateEdit {{
    background-color: #FFFFFF;
    border: 1px solid #9CBDB8;
    border-radius: 6px;
    padding: 5px 8px;
    min-height: 22px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDateEdit:focus {{
    border: 2px solid {COLOR_ACCENT};
}}

/* Вкладки */
QTabWidget::pane {{
    border: 1px solid #CFE5DF;
    border-radius: 8px;
    top: -1px;
}}
QTabBar::tab {{
    background: #EFF8F5;
    border: 1px solid #CFE5DF;
    border-bottom: none;
    padding: 8px 22px;
    margin-right: 3px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{
    background: {COLOR_ACCENT};
    color: #000000;
    font-weight: bold;
}}

/* Карточка товара */
#ProductCard {{
    background-color: #FFFFFF;
    border: 1px solid #CFE5DF;
    border-radius: 10px;
}}
#CardTitle {{
    font-size: 11pt;
    font-weight: bold;
}}
#CardMuted {{
    color: {COLOR_MUTED};
    font-size: 9.5pt;
}}
#CardPrice {{
    font-size: 14pt;
    font-weight: bold;
    color: #000000;
}}
#CardOldPrice {{
    color: #C0392B;
    font-size: 9.5pt;
}}
#DiscountBadge {{
    background-color: {COLOR_DISCOUNT};
    color: #FFFFFF;
    border-radius: 8px;
    padding: 1px 8px;
    font-size: 9pt;
    font-weight: bold;
}}
#StockOk {{ color: {COLOR_MUTED}; }}
#StockLow {{ color: #B03A2E; font-weight: bold; }}
#StockNone {{ color: #1F618D; font-weight: bold; }}

/* Таблицы */
QTableWidget, QTableView {{
    background-color: #FFFFFF;
    alternate-background-color: #F4FBF8;
    gridline-color: #D9ECE6;
    border: 1px solid #CFE5DF;
    border-radius: 8px;
    selection-background-color: {COLOR_BG_ALT};
    selection-color: #000000;
}}
QHeaderView::section {{
    background-color: {COLOR_BG_ALT};
    border: none;
    border-right: 1px solid #C4E4DA;
    border-bottom: 1px solid #C4E4DA;
    padding: 6px;
    font-weight: bold;
}}

/* Прочее */
QScrollArea {{
    border: none;
    background: transparent;
}}
QGroupBox {{
    border: 1px solid #CFE5DF;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: bold;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
}}
QStatusBar {{
    background-color: {COLOR_BG_ALT};
}}
QToolTip {{
    background-color: #123B3A;
    color: #FFFFFF;
    border: none;
    padding: 5px;
}}
"""
