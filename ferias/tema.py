"""Paleta verde-musgo e estilos do painel PySide6."""

TEMA = """
QMainWindow, QDialog, QWidget#corpo, QScrollArea {
    background: #17211B;
    color: #EEF3EC;
}
QFrame#secao, QFrame#alertas {
    background: #223028;
    border-radius: 12px;
}
QFrame#alertas {
    background: #1C2921;
}
QFrame#separador {
    background: #34463A;
}
QLabel {
    background: transparent;
    color: #EEF3EC;
}
QLabel#titulo { font-size: 23px; font-weight: 700; }
QLabel#tituloSecao { font-size: 15px; font-weight: 650; }
QLabel#tituloRegistro { font-weight: 650; }
QLabel#detalhe, QLabel#muted { color: #B9C6BA; }
QLabel#atencao { color: #E0C694; }
QLabel#saldoNegativo, QLabel#erro { color: #F1B8B2; }
QLabel#saldoNegativo { font-weight: 650; }
QLabel#erro { background: #493333; border-radius: 6px; padding: 6px; }
QLabel#contador {
    background: #34463A;
    color: #EEF3EC;
    border-radius: 7px;
    padding: 2px 7px;
    min-width: 14px;
}
QPushButton, QLineEdit, QDateEdit, QComboBox {
    background: #223028;
    color: #EEF3EC;
    border: 1px solid #637D68;
    border-radius: 6px;
    padding: 6px 8px;
}
QLineEdit { selection-background-color: #435E4A; placeholder-text-color: #B9C6BA; }
QLineEdit[pendente="true"] { border-color: #E0C694; placeholder-text-color: #E0C694; }
QLineEdit[pendente="true"]:focus { border-color: #D1E6C9; }
QPushButton:hover { background: #34463A; }
QPushButton:pressed { background: #435E4A; }
QPushButton:focus, QLineEdit:focus, QDateEdit:focus, QComboBox:focus { border-color: #D1E6C9; }
QComboBox QAbstractItemView {
    background: #223028;
    color: #EEF3EC;
    selection-background-color: #9DB89A;
    selection-color: #17211B;
}
QPushButton#acaoPrincipal {
    background: #9DB89A;
    color: #17211B;
    border-color: #9DB89A;
    font-weight: 650;
}
QPushButton#acaoPrincipal:hover { background: #B5CBB1; }
QPushButton#acaoPrincipal:pressed { background: #88A484; }
QPushButton#acaoPrincipal:focus { border-color: #EEF3EC; }
QPushButton#atalhoAlertas { color: #E0C694; }
QPushButton#discreto {
    padding: 3px 6px;
    color: #B9C6BA;
    border-color: #34463A;
}
QPushButton#discreto:focus { border-color: #D1E6C9; }
QPushButton:disabled, QPushButton#acaoPrincipal:disabled {
    background: #34463A;
    color: #B9C6BA;
    border-color: #34463A;
}
QDateEdit::drop-down { subcontrol-origin: padding; width: 21px; }
QCalendarWidget QWidget { background: #223028; color: #EEF3EC; }
QCalendarWidget QToolButton { color: #EEF3EC; }
QCalendarWidget QAbstractItemView {
    selection-background-color: #9DB89A;
    selection-color: #17211B;
}
QScrollBar:vertical { background: #17211B; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #637D68; border-radius: 5px; min-height: 28px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""

