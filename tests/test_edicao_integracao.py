"""Integração com folhas e interface locais, sempre com dados inventados."""

import json
import os
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from PySide6.QtCore import QDate
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QScrollArea

from ferias.dialogo import EditorFerias
from ferias.dominio import processar_pessoa
from ferias.edicao import Conflito, ErroEdicao
from ferias.gravacao import abrir_edicao, desfazer, salvar
from ferias.infraestrutura import FonteTabela
from ferias.interface import PainelFerias
from ferias.ods import OFFICE, TABLE, TEXT, linhas_ods
from tests.test_edicao import criar_editavel, criar_excel, FIM, NOVOS, VAZIO


def folha(arquivo):
    with ZipFile(arquivo) as z:
        raiz = ET.fromstring(z.read("content.xml"))
    aba = list(raiz.iter(TABLE + "table"))[1]
    return raiz, list(aba.iter(TABLE + "table-row"))


def ficticia(arquivo, repetida=False):
    criar_editavel(arquivo)
    raiz, linhas = folha(arquivo)
    raiz.set("xmlns:of", "urn:oasis:names:tc:opendocument:xmlns:of:1.2")
    for linha, nome in ((linhas[4], "Grupo Z fictício"), (linhas[7], "Grupo A fictício")):
        linha[1].find(TEXT + "p").text = nome
        linha[2].set(OFFICE + "string-value", "teste-" + nome[6])
    linhas[4][5].set(TABLE + "style-name", "data")
    if repetida:
        linhas[4].set(TABLE + "number-rows-repeated", "3")
    else:
        linhas[4][5].set(TABLE + "formula", "of:=SUM([.D5:.E5])")
    with ZipFile(arquivo, "w") as pacote:
        pacote.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        pacote.writestr("content.xml", ET.tostring(raiz, encoding="utf-8"))


def celulas(arquivo):
    # Expansão limitada às colunas lidas e às linhas fictícias com dados.
    return {n: tuple(v) for n, _, v in linhas_ods(arquivo, "dados", 64)}


class Integracao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["teste", "-platform", "offscreen"])
        # O plugin offscreen no Windows não descobre as fontes da área de trabalho.
        if os.name == "nt":
            fontes = Path(os.environ["WINDIR"]) / "Fonts"
            for nome in ("segoeui.ttf", "segoeuib.ttf"):
                QFontDatabase.addApplicationFont(str(fontes / nome))
            cls.app.setFont(QFont("Segoe UI", 10))

    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.config = self.pasta / "config.json"
        self.config.write_bytes((Path(__file__).resolve().parents[1] / "config.example.json").read_bytes())
        self.arquivo = self.pasta / "ficticia.ods"
        ficticia(self.arquivo)
        privado = patch("ferias.gravacao.Path.home", return_value=self.pasta / "usuario")
        privado.start()
        self.addCleanup(privado.stop)
        self.fonte = FonteTabela(self.config)
        self.fonte.carregar(self.arquivo.name)

    def painel(self):
        janela = PainelFerias(self.config)
        self.addCleanup(janela.close)
        janela.resize(540, 600)
        janela.show()
        self.app.processEvents()
        return janela

    def editor(self, dias=None, *, desconto=0, intervalo=40):
        if dias is None:
            pessoa = self.fonte.pessoas[0]
            versao, bloqueios = abrir_edicao(self.fonte, pessoa)
        else:
            blocos = []
            for i, quantidade in enumerate(dias):
                inicio = date(2027, 1, 5) + timedelta(days=i * intervalo)
                blocos.append((quantidade, inicio, inicio + timedelta(days=quantidade)))
            pessoa = processar_pessoa(5, "", "Pessoa fictícia", blocos, desconto)
            versao, bloqueios = self.fonte.versao, {}
        janela = EditorFerias(self.painel(), self.fonte, pessoa, versao, bloqueios)
        self.addCleanup(janela.close)
        janela.resize(500, 540)
        janela.show()
        self.app.processEvents()
        return janela

    def test_tipo_detectado_sem_mudar_dados(self):
        for dias, nome in [((30,), "30 dias"), ((15, 15), "15 + 15 dias"),
                           ((10, 10, 10), "10 + 10 + 10 dias"), ((12, 8), "Personalizado")]:
            with self.subTest(dias=dias):
                janela = self.editor(dias)
                self.assertEqual(janela.tipo.currentText(), nome)
                self.assertEqual([d for d, _ in janela.valores() if d], list(map(str, dias)))
                self.assertFalse(janela.gravar.isEnabled())
                janela.close()

    def test_tipo_unica_para_duas_data_obrigatoria_e_sobreposicao(self):
        janela = self.editor((30,))
        janela.tipo.setCurrentText("15 + 15 dias")
        self.assertEqual(janela.valores(), [("15", "05/01/2027"), ("15", ""), ("", "")])
        self.assertEqual(janela.campos[0].apresentacao.text(), "20/01/2027")
        self.assertIn("2ª parcela", janela.mensagem.text())
        self.assertIn("Parcelas: 30 dias", janela.resumo.text())
        self.assertIn("Depois: 0 dias", janela.resumo.text())
        self.assertFalse(janela.gravar.isEnabled())
        data = janela.campos[1].inicio
        self.assertTrue(data.property("pendente"))
        data.setText("19/01/2027")
        self.assertFalse(data.property("pendente"))
        self.assertIn("sobrepostas", janela.mensagem.text())
        self.assertFalse(janela.gravar.isEnabled())
        data.setText("20/01/2027")
        self.assertEqual(janela.tipo.currentText(), "15 + 15 dias")
        self.assertTrue(janela.gravar.isEnabled())

    def test_tipo_duas_para_unica_ou_tres(self):
        unica = self.editor((15, 15))
        unica.tipo.setCurrentText("30 dias")
        self.assertEqual(unica.valores(), [("30", "05/01/2027"), ("", ""), ("", "")])
        self.assertIn("2ª parcela será limpa ao salvar", unica.mensagem.text())
        self.assertTrue(unica.gravar.isEnabled())
        tres = self.editor((15, 15))
        tres.tipo.setCurrentText("10 + 10 + 10 dias")
        self.assertEqual(tres.valores(), [("10", "05/01/2027"), ("10", "14/02/2027"), ("10", "")])
        self.assertTrue(tres.campos[2].inicio.property("pendente"))
        self.assertFalse(tres.gravar.isEnabled())

    def test_tipo_tres_para_duas_preserva_datas_e_avisa_mesmo_com_sobreposicao(self):
        janela = self.editor((10, 10, 10), intervalo=10)
        janela.tipo.setCurrentText("15 + 15 dias")
        self.assertEqual(janela.valores(), [("15", "05/01/2027"), ("15", "15/01/2027"), ("", "")])
        self.assertIn("3ª parcela será limpa ao salvar", janela.mensagem.text())
        self.assertIn("sobrepostas", janela.mensagem.text())
        self.assertFalse(janela.gravar.isEnabled())
        janela.campos[1].inicio.setText("20/01/2027")
        self.assertIn("3ª parcela será limpa ao salvar", janela.mensagem.text())
        self.assertTrue(janela.gravar.isEnabled())

    def test_tipo_personalizado_para_padrao_e_digitacao_manual(self):
        janela = self.editor((12, 8))
        antes = janela.valores()
        janela.tipo.setCurrentText("15 + 15 dias")
        self.assertEqual(janela.valores(), [("15", antes[0][1]), ("15", antes[1][1]), ("", "")])
        dias = janela.campos[1].dias
        dias.selectAll()
        QTest.keyClicks(dias, "13")
        self.assertEqual(janela.tipo.currentText(), "Personalizado")
        self.assertEqual(janela.valores()[1], ("13", antes[1][1]))
        self.assertIn("Depois: 2 dias", janela.resumo.text())

    def test_tipo_restante_negativo_exige_confirmacao(self):
        janela = self.editor((12, 8), desconto=3)
        janela.tipo.setCurrentText("15 + 15 dias")
        self.assertTrue(janela.gravar.isEnabled())
        self.assertIn("Depois: -3 dias", janela.resumo.text())
        with patch("ferias.dialogo.confirmar", return_value=False) as confirmar, patch("ferias.dialogo.salvar") as gravar:
            janela.gravar.click()
            self.assertIn("Restante negativo: -3 dias", confirmar.call_args.args[2])
            gravar.assert_not_called()

    def test_tipo_janela_pequena_cancelar_sem_alterar_ods_ou_criar_backup(self):
        antes = self.arquivo.read_bytes()
        janela = self.editor()
        janela.tipo.setCurrentText("10 + 10 + 10 dias")
        self.app.processEvents()
        self.assertEqual(janela.findChild(QScrollArea).horizontalScrollBar().maximum(), 0)
        self.assertLessEqual(janela.width(), 500)
        self.assertTrue(janela.tipo.isVisible())
        self.assertFalse(janela.gravar.isEnabled())
        next(b for b in janela.findChildren(QPushButton) if b.text() == "Cancelar").click()
        self.assertFalse(janela.isVisible())
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertFalse((self.pasta / "backups-ferias").exists())

    def test_tipo_salvar_ods_backup_e_desfazer(self):
        antes = self.arquivo.read_bytes()
        janela = self.editor()
        janela.tipo.setCurrentText("15 + 15 dias")
        janela.campos[1].inicio.setText("01/02/2026")
        self.assertTrue(janela.gravar.isEnabled())
        self.assertEqual(self.arquivo.read_bytes(), antes)
        self.assertFalse((self.pasta / "backups-ferias").exists())
        janela.gravar.click()
        self.assertTrue(janela.backup)
        self.assertEqual((self.pasta / "backups-ferias" / janela.backup).read_bytes(), antes)
        self.fonte.carregar()
        parcelas = self.fonte.pessoas[0].parcelas
        self.assertEqual([(p.bloco.dias, p.bloco.apresentacao) for p in parcelas],
                         [(15, date(2026, 1, 16)), (15, date(2026, 2, 16))])
        desfazer(self.fonte)
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_alvo_filtrado_ordenado_e_comparacao_celula_a_celula(self):
        antes = celulas(self.arquivo)
        janela = self.painel()
        janela.data.setDate(QDate(2026, 1, 1))
        janela.busca.setText("grupo")
        self.assertEqual([janela.pessoas.itemData(i) for i in range(janela.pessoas.count())], [10, 5])
        janela.pessoas.setCurrentIndex(1)
        self.assertEqual(janela.secoes[0].contador.text(), "2")
        self.assertEqual(janela.centralWidget().horizontalScrollBar().maximum(), 0)

        def exercitar(dialogo):
            dialogo.show()
            self.app.processEvents()
            self.assertEqual(dialogo.pessoa.linha, 5)
            self.assertFalse(dialogo.gravar.isEnabled())
            self.assertEqual(dialogo.findChild(QScrollArea).horizontalScrollBar().maximum(), 0)
            bloco = dialogo.campos[0]
            bloco.inicio.setText("31/02/2027")
            self.assertFalse(dialogo.gravar.isEnabled())
            bloco.inicio.setText("02/04/2027")
            bloco.dias.setText("15")
            self.assertEqual(bloco.apresentacao.text(), "17/04/2027")
            self.assertTrue(dialogo.gravar.isEnabled())
            dialogo.gravar.click()
            return dialogo.result()

        with patch.object(EditorFerias, "exec", exercitar):
            janela.botao_editar.click()
        self.app.processEvents()
        self.assertTrue(janela.sucesso.isVisible())
        self.assertEqual(janela.secoes[0].contador.text(), "1")
        self.assertEqual(janela.busca.text(), "grupo")
        depois = celulas(self.arquivo)
        self.assertEqual(antes.keys(), depois.keys())
        mudancas = []
        for n in antes:
            self.assertEqual(len(antes[n]), len(depois[n]))
            for i, (velha, nova) in enumerate(zip(antes[n], depois[n]), 1):
                if velha != nova:
                    mudancas.append((n, i))
        self.assertEqual(mudancas, [(5, 4), (5, 5), (5, 6)])
        self.assertEqual(janela.fonte.listar(), [self.arquivo.name])
        with patch("ferias.interface.confirmar", return_value=True):
            janela.botao_desfazer.click()
        self.assertEqual(antes, celulas(self.arquivo))
        self.assertEqual(janela.secoes[0].contador.text(), "2")

    def test_cartao_abre_linha_correta_e_cancelar_alerta_nao_grava(self):
        janela = self.painel()
        janela.data.setDate(QDate(2026, 1, 1))
        janela.busca.setText("grupo z")
        self.app.processEvents()
        antes = self.arquivo.read_bytes()
        abertos = []

        def exercitar(dialogo):
            abertos.append(dialogo.pessoa.linha)
            dialogo.campos[0].dias.setText("31")
            with patch("ferias.dialogo.confirmar", return_value=False) as confirmar:
                dialogo.gravar.click()
                self.assertIn("negativo", confirmar.call_args.args[2])
            return 0

        botao = next(b for b in janela.secoes[0].findChildren(QPushButton) if b.isVisible())
        with patch.object(EditorFerias, "exec", exercitar):
            botao.click()
        self.assertEqual(abertos, [5])
        self.assertEqual(self.arquivo.read_bytes(), antes)

    def test_checagem_do_unico_na_linha(self):
        p = self.fonte.pessoas[0]
        self.assertTrue(p.unico)
        errado = replace(p, unico="outra pessoa fictícia")
        self.fonte.pessoas[0] = errado
        with self.assertRaises(Conflito):
            salvar(self.fonte, errado, NOVOS, self.fonte.versao)

    def test_ods_preserva_formula_estilo_cache_e_limpeza(self):
        p = self.fonte.pessoas[0]
        versao, restricoes = abrir_edicao(self.fonte, p)
        self.assertFalse(restricoes)
        salvar(self.fonte, p, NOVOS, versao)
        self.fonte.carregar()
        self.assertEqual(self.fonte.pessoas[0].parcelas[0].bloco.apresentacao, FIM)
        _, linhas = folha(self.arquivo)
        self.assertEqual(linhas[4][3].get(OFFICE + "value-type"), "float")
        self.assertEqual(linhas[4][4].get(OFFICE + "date-value"), "2027-04-02")
        fim = linhas[4][5]
        self.assertEqual(fim.get(TABLE + "style-name"), "data")
        self.assertEqual(fim.get(TABLE + "formula"), "of:=SUM([.D5:.E5])")
        self.assertEqual(fim.get(OFFICE + "date-value"), "2027-04-17")
        salvar(self.fonte, self.fonte.pessoas[0], [VAZIO] * 3, self.fonte.versao, confirmado=True)
        _, linhas = folha(self.arquivo)
        self.assertEqual(linhas[4][5].get(TABLE + "formula"), "of:=SUM([.D5:.E5])")
        self.assertFalse(linhas[4][5].get(OFFICE + "date-value"))
        self.fonte.carregar()
        self.assertNotIn(5, [p.linha for p in self.fonte.pessoas])

    def test_ods_bloqueia_formula_em_dias_inicio_e_referencia_a_outra_linha(self):
        for indice, formula in ((3, "of:=15+15"), (4, "of:=[.E6]"), (5, "of:=SUM([.D6:.E6])")):
            with self.subTest(indice=indice):
                ficticia(self.arquivo)
                raiz, linhas = folha(self.arquivo)
                linhas[4][indice].set(TABLE + "formula", formula)
                raiz.set("xmlns:of", "urn:oasis:names:tc:opendocument:xmlns:of:1.2")
                with ZipFile(self.arquivo, "w") as pacote:
                    pacote.writestr("content.xml", ET.tostring(raiz, encoding="utf-8"))
                self.fonte.carregar()
                antes = self.arquivo.read_bytes()
                with self.assertRaisesRegex(ErroEdicao, "fórmula"):
                    salvar(self.fonte, self.fonte.pessoas[0], NOVOS, self.fonte.versao)
                self.assertEqual(antes, self.arquivo.read_bytes())

    def test_xlsx_perfil_dados_preserva_unico_desconto_e_recompensa(self):
        cfg = json.loads(self.config.read_text(encoding="utf-8"))
        cfg["por_formato"][".xlsx"] = cfg["por_formato"][".ods"]
        self.config.write_text(json.dumps(cfg), encoding="utf-8")
        arquivo = self.pasta / "perfil.xlsx"
        livro = Workbook()
        aba = livro.active
        aba.title = "dados"
        aba["B5"], aba["C5"] = "Exemplo Fictício", "teste"
        aba["D5"], aba["E5"], aba["F5"] = 10, FIM, "=SUM(D5:E5)"
        aba["F5"].number_format = "dd/mm/yyyy"
        aba["AL5"], aba["BL5"] = 2, 4
        livro.save(arquivo)
        livro.close()
        self.fonte.carregar(arquivo.name)
        salvar(self.fonte, self.fonte.pessoas[0], NOVOS, self.fonte.versao)
        self.fonte.carregar()
        p = self.fonte.pessoas[0]
        self.assertEqual((p.unico, p.dispensa, p.recompensa, p.saldo_final), ("teste", 2, 4, 13))
        self.assertEqual(p.parcelas[0].bloco.apresentacao, FIM)

    def test_linha_e_colunas_repetidas_preservam_vizinhas_desconto_e_recompensa(self):
        ficticia(self.arquivo, repetida=True)
        self.fonte.carregar()
        antes = self.fonte.pessoas.copy()
        p = antes[1]
        self.assertEqual(p.linha, 6)
        salvar(self.fonte, p, [NOVOS[0], ("15", "01/05/2027"), VAZIO], self.fonte.versao)
        self.fonte.carregar()
        self.assertEqual(self.fonte.pessoas[0], antes[0])
        self.assertEqual(self.fonte.pessoas[2:], antes[2:])
        self.assertEqual(len(self.fonte.pessoas[1].parcelas), 2)
        valores = celulas(self.arquivo)
        for i in [1, 2, 3, *range(10, 65)]:
            self.assertEqual(valores[6][i - 1], valores[5][i - 1])
        self.assertEqual(valores[6][37].valor, 0)
        self.assertEqual(valores[6][63].valor, 4)

    def test_xlsx_formula_cache_e_limpeza(self):
        arquivo = self.pasta / "ficticia.xlsx"
        criar_excel(arquivo, True)
        livro = load_workbook(arquivo)
        livro.active["E2"].number_format = "dd/mm/yyyy"
        livro.save(arquivo)
        livro.close()
        self.fonte.carregar(arquivo.name)
        p = self.fonte.pessoas[0]
        versao, _ = abrir_edicao(self.fonte, p)
        salvar(self.fonte, p, NOVOS, versao)
        self.fonte.carregar()
        self.assertEqual(self.fonte.pessoas[0].parcelas[0].bloco.apresentacao, FIM)
        livro = load_workbook(arquivo)
        self.assertEqual(livro.active["E2"].value, "=D2+C2")
        self.assertEqual(livro.active["E2"].number_format, "dd/mm/yyyy")
        livro.close()
        salvar(self.fonte, self.fonte.pessoas[0], [VAZIO] * 3, self.fonte.versao, confirmado=True)
        self.fonte.carregar()
        self.assertFalse(self.fonte.pessoas[0].parcelas)
        livro = load_workbook(arquivo)
        self.assertEqual(livro.active["E2"].value, "=D2+C2")
        livro.close()

    def test_mensagem_nome_exato_e_candidatos_sem_backups(self):
        cfg = json.loads(self.config.read_text(encoding="utf-8"))
        cfg["arquivo"] = "Ausente Fictícia.ods"
        self.config.write_text(json.dumps(cfg), encoding="utf-8")
        for nome in ("outra.xlsx", "dados.csv", ".ferias-temporario.ods"):
            (self.pasta / nome).touch()
        backups = self.pasta / "backups-ferias"
        backups.mkdir()
        (backups / "copia.ods").touch()
        janela = self.painel()
        for nome in (cfg["arquivo"], self.arquivo.name, "outra.xlsx", "dados.csv"):
            self.assertIn(nome, janela.erro.text())
        self.assertNotIn("copia.ods", janela.erro.text())
        self.assertNotIn("temporario", janela.erro.text())
