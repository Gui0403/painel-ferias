"""Exibição progressiva dos grupos anuais em tabelas fictícias."""

import csv
import json
import os
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from ferias.dialogo import EditorFerias
from ferias.interface import PainelFerias


def tabela(arquivo, total):
    with arquivo.open("w", encoding="utf-8", newline="") as saida:
        gravar = csv.writer(saida).writerow
        gravar(list("ABCDEFGHIJKL"))
        for i in range(1, total + 1):
            # Linhas intercaladas para distinguir a posição no grupo da linha original.
            for grupo, mes in (("Futuro", "10"), ("Concluído", "01")):
                nome = f"{grupo} fictício {i:02}"
                gravar(["", nome, 30, f"01/{mes}/2026", f"31/{mes}/2026"] + [""] * 7)


def nomes(secao):
    return [r.text() for r in secao.findChildren(QLabel, "tituloRegistro") if r.isVisible()]


class SituacaoAno(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["teste", "-platform", "offscreen"])
        if os.name == "nt":
            for nome in ("segoeui.ttf", "segoeuib.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / nome))
            cls.app.setFont(QFont("Segoe UI", 10))

    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        pasta = Path(temporaria.name)
        self.antes = {}
        for n in (0, 3, 8, 23, 35):
            arquivo = pasta / f"grupo-{n}.csv"
            tabela(arquivo, n)
            self.antes[arquivo] = sha256(arquivo.read_bytes()).digest()
        modelo = Path(__file__).resolve().parents[1] / "config.example.json"
        config = json.loads(modelo.read_text(encoding="utf-8"))
        config["arquivo"] = "grupo-35.csv"
        caminho = pasta / "config.json"
        caminho.write_text(json.dumps(config), encoding="utf-8")
        self.painel = PainelFerias(caminho)
        self.addCleanup(self.painel.close)
        self.painel.data.setDate(QDate(2026, 6, 15))
        self.painel.show()
        self.app.processEvents()
        self.grupos = self.painel.secoes_ano

    def tearDown(self):
        for arquivo, antes in self.antes.items():
            self.assertEqual(sha256(arquivo.read_bytes()).digest(), antes)

    def test_vazio_pequeno_e_limite_sem_botao(self):
        for n in (0, 3, 8):
            self.painel.selecionar_fonte(f"grupo-{n}.csv")
            self.app.processEvents()
            for grupo in self.grupos:
                self.assertEqual(grupo.contador.text(), str(n))
                self.assertEqual(len(nomes(grupo)), n)
                self.assertFalse(grupo.expandir.isVisible())

    def test_blocos_independentes_contador_e_teclado(self):
        grupo, outro = self.grupos
        botao = grupo.expandir
        self.painel.resize(540, 600)
        botao.setFocus(Qt.FocusReason.TabFocusReason)
        self.app.processEvents()
        area = self.painel.centralWidget()
        area.ensureWidgetVisible(botao)
        self.assertTrue(botao.hasFocus())
        for n, texto in [(8, "Ver mais (restam 27)"), (20, "Ver mais (restam 15)"),
                         (32, "Ver mais (restam 3)"), (35, "Ver menos")]:
            self.assertEqual(nomes(grupo), [f"Futuro fictício {i:02}" for i in range(1, n + 1)])
            self.assertEqual(grupo.contador.text(), "35")
            self.assertEqual(len(nomes(outro)), 8)
            self.assertEqual(botao.text(), texto)
            QTest.keyClick(botao, Qt.Key.Key_Space)
            self.app.processEvents()
            self.app.processEvents()
            for _ in range(min(12, 35 - n)):
                foco = self.app.focusWidget()
                self.assertEqual(foco.text(), "Editar férias")
                QTest.keyClick(foco, Qt.Key.Key_Tab)
            self.assertTrue(botao.hasFocus())
            self.assertTrue(area.viewport().rect().contains(botao.mapTo(area.viewport(), botao.rect().center())))
        self.assertEqual(len(nomes(grupo)), 8)
        self.assertEqual(botao.text(), "Ver mais (restam 27)")

    def test_busca_alcanca_recolhidos_e_mudancas_reiniciam_ambos(self):
        self.painel.busca.setText("concluido ficticio 34")
        self.app.processEvents()
        self.assertEqual(nomes(self.grupos[1]), ["Concluído fictício 34"])
        self.assertFalse(self.grupos[1].expandir.isVisible())
        self.painel.busca.clear()
        for acao in (lambda: self.painel.busca.setText("fictício"),
                     lambda: self.painel.periodo.setCurrentIndex(1),
                     lambda: self.painel.deslocar(1),
                     lambda: self.painel.selecionar_fonte("grupo-23.csv")):
            for grupo in self.grupos:
                grupo.expandir.click()
            self.app.processEvents()
            self.assertEqual([len(nomes(g)) for g in self.grupos], [20, 20])
            acao()
            self.app.processEvents()
            self.assertEqual([len(nomes(g)) for g in self.grupos], [8, 8])
        self.assertEqual([g.contador.text() for g in self.grupos], ["23", "23"])

    def test_editar_pessoa_revelada_sob_busca_preserva_linha(self):
        self.painel.busca.setText("concluido")
        grupo = self.grupos[1]
        grupo.expandir.click()
        self.app.processEvents()
        nome = next(r for r in grupo.findChildren(QLabel, "tituloRegistro")
                    if r.isVisible() and r.text() == "Concluído fictício 17")
        abertas = []

        def cancelar(dialogo):
            abertas.append((dialogo.pessoa.linha, dialogo.pessoa.nome))
            return 0

        with patch.object(EditorFerias, "exec", cancelar):
            nome.parentWidget().findChild(QPushButton).click()
        self.assertEqual(abertas, [(35, "Concluído fictício 17")])
        self.assertEqual(len(nomes(grupo)), 20)

    def test_janela_pequena_e_grande_sem_rolagem_horizontal(self):
        for largura, altura in ((540, 600), (1440, 900)):
            self.painel.resize(largura, altura)
            self.app.processEvents()
            for grupo in self.grupos:
                grupo.expandir.click()
            self.app.processEvents()
            self.assertEqual(self.painel.centralWidget().horizontalScrollBar().maximum(), 0)
            self.assertEqual(self.painel.em_colunas, largura >= 1000)
            for grupo in self.grupos:
                self.assertGreaterEqual(grupo.expandir.width(), grupo.expandir.sizeHint().width())
