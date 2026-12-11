import io
import unittest
from contextlib import redirect_stdout
from datetime import date

from ferias.dominio import processar_pessoa
from ferias.terminal import conferir


class TesteTerminal(unittest.TestCase):
    def test_conferencia_mostra_contadores_saldos_e_dispensa(self):
        dia = date(2026, 12, 10)
        for dispensa in (3, 3.0, "3 dias"):
            with self.subTest(dispensa=dispensa):
                pessoa = processar_pessoa(
                    2, "0001", "Pessoa Fictícia",
                    [(10, dia, "20/12/2026"), (10, "20/12/2026", "30/12/2026"), (None, None, None)],
                    dispensa,
                )
                saida = io.StringIO()
                with redirect_stdout(saida):
                    conferir([pessoa], dia)
                for trecho in ("Entrando de férias (1)", "Apresentando-se de férias (0)",
                               "Em férias no dia (1)", "saldo após parcela: 20",
                               "saldo final: 7", "dispensa: 3 dias"):
                    self.assertIn(trecho, saida.getvalue())
