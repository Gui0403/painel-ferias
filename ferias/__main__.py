"""Inicialização do painel PySide6.

`--verificar SAIDA` abre o painel sem mostrar a janela, carrega a planilha padrão da pasta,
grava SAIDA/verificacao.json e SAIDA/janela.png e sai. Serve para conferir o executável
num computador ou contêiner sem tela.
"""

import json
import os
import sys
from pathlib import Path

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


def verificar(saida):
    from . import CREDITO, __version__
    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    app = criar_aplicacao()
    painel = PainelFerias()
    painel.resize(1040, 760)
    painel.show()
    app.processEvents()
    relatorio = {
        "versao": __version__,
        "credito": painel.credito.text() == CREDITO,
        "congelado": bool(getattr(sys, "frozen", False)),
        "pasta": str(painel.fonte.pasta),
        "planilhas": painel.fonte.listar() if painel.fonte.pasta.is_dir() else [],
        "aberta": painel.fonte.arquivo,
        "pessoas": len(painel.fonte.pessoas or []),
        "erro": painel.erro.text() if not painel.erro.isHidden() else "",
        "tela_vazia": not painel.vazio.isHidden(),
        "troca": {},
    }
    painel.grab().save(str(saida / "janela.png"))
    for nome in relatorio["planilhas"]:
        painel.selecionar_fonte(nome)
        app.processEvents()
        relatorio["troca"][nome] = (len(painel.fonte.pessoas or []) if painel.fonte.arquivo == nome
                                    else "erro: " + painel.erro.text())
    (saida / "verificacao.json").write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    painel.close()
    return 0


def main(argumentos=None):
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    if len(argumentos) == 2 and argumentos[0] == "--verificar":
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        return verificar(argumentos[1])
    app = criar_aplicacao()
    painel = PainelFerias()
    painel.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
