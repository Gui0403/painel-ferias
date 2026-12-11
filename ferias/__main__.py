"""Inicialização do painel PySide6."""

from PySide6.QtCore import QLocale
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from .interface import PainelFerias


def criar_aplicacao():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    return app


def main():
    app = criar_aplicacao()
    painel = PainelFerias()
    painel.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
