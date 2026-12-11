import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from ferias.apresentacao import PERIODOS, preparar_painel
from ferias.dominio import processar_pessoa
from ferias.interface import PainelFerias


DIA = date(2026, 12, 10)
DEZ_DIAS = timedelta(days=10)
UM_DIA = timedelta(days=1)


def pessoa_com_evento(nome, evento, retorno=False):
    inicio = evento - DEZ_DIAS if retorno else evento
    return processar_pessoa(2, "F001", nome, [(10, inicio, inicio + DEZ_DIAS)], None)


def titulos(grupo):
    return [card[0].split(" — ")[0] for card in grupo]


class TesteFiltroEventos(unittest.TestCase):
    def test_hoje_exclui_ontem_amanha_e_ferias_em_andamento(self):
        pessoas = [
            pessoa_com_evento(f"{tipo} {rotulo}", DIA + timedelta(days=diferenca), retorno)
            for retorno, tipo in ((False, "Entrada"), (True, "Apresentação"))
            for diferenca, rotulo in ((-1, "ontem"), (0, "hoje"), (1, "amanhã"))
        ]
        pessoas.append(pessoa_com_evento("Em andamento", DIA - timedelta(days=4)))
        painel = preparar_painel(pessoas, DIA)
        self.assertEqual(tuple(map(titulos, painel.movimentos)), (["Entrada hoje"], ["Apresentação hoje"]))

    def test_bordas_inclusivas_em_cada_lista(self):
        cenarios = (
            (PERIODOS[1], date(2026, 12, 7), date(2026, 12, 13)),
            (PERIODOS[2], date(2026, 12, 1), date(2026, 12, 31)),
        )
        for periodo, inicio, fim in cenarios:
            for indice, retorno in enumerate((False, True)):
                with self.subTest(periodo=periodo, retorno=retorno):
                    pessoas = [
                        pessoa_com_evento(rotulo, dia, retorno)
                        for rotulo, dia in (("Antes", inicio - UM_DIA), ("Primeiro", inicio),
                                            ("Último", fim), ("Depois", fim + UM_DIA))
                    ]
                    painel = preparar_painel(pessoas, DIA, periodo=periodo)
                    self.assertEqual(titulos(painel.movimentos[indice]), ["Primeiro", "Último"])

    def test_busca_restringe_o_periodo_nas_duas_listas(self):
        pessoas = [
            pessoa_com_evento(f"{nome} {tipo}", dia, retorno)
            for retorno, tipo in ((False, "Entrada"), (True, "Apresentação"))
            for nome, dia in (("Alvo", DIA), ("Outra", DIA), ("Alvo fora", DIA + UM_DIA))
        ]
        painel = preparar_painel(pessoas, DIA, "alvo")
        self.assertEqual(tuple(map(titulos, painel.movimentos)), (["Alvo Entrada"], ["Alvo Apresentação"]))


class TesteControlesDoPainel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["teste", "-platform", "offscreen"])

    def test_botao_hoje_restaura_periodo_diario_e_atualiza_cartoes(self):
        hoje = QDate.currentDate().toPython()
        with TemporaryDirectory() as pasta:
            janela = PainelFerias(Path(pasta) / "config.json")
            try:
                janela.fonte.pessoas = [
                    pessoa_com_evento(f"{tipo} {rotulo}", hoje + timedelta(days=diferenca), retorno)
                    for retorno, tipo in ((False, "Entrada"), (True, "Apresentação"))
                    for diferenca, rotulo in ((-1, "ontem"), (0, "hoje"), (1, "amanhã"))
                ]
                janela.data.setDate(QDate.currentDate().addDays(-1))
                janela.periodo.setCurrentText(PERIODOS[2])
                janela.show()
                self.app.processEvents()
                botao = next(b for b in janela.findChildren(QPushButton) if b.text() == "Hoje")
                botao.click()
                self.app.processEvents()

                self.assertEqual(janela.data.date(), QDate.currentDate())
                self.assertEqual(janela.periodo.currentText(), PERIODOS[0])
                for secao, nome in zip(janela.secoes, ("Entrada hoje", "Apresentação hoje")):
                    visiveis = [r.text() for r in secao.findChildren(QLabel, "tituloRegistro") if r.isVisible()]
                    self.assertEqual(titulos([(texto,) for texto in visiveis]), [nome])
                    self.assertEqual(int(secao.contador.text()), len(visiveis))
            finally:
                janela.close()

