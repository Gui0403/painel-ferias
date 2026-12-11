import unittest
from datetime import date, datetime

from ferias.dominio import ALERTA_RESTANTE_NEGATIVO, ler_data, listas_do_dia, processar_pessoa


DIA = date(2026, 12, 10)
VAZIO = (None, None, None)


def pessoa(*blocos, dispensa=None):
    return processar_pessoa(2, "0001", "Pessoa Fictícia", blocos, dispensa)


class TesteRegras(unittest.TestCase):
    def test_parcela_unica_e_limites_das_listas(self):
        registro = pessoa((30, "10/12/2026", "2027-01-09"), VAZIO, VAZIO)
        parcela, = registro.parcelas
        self.assertEqual((parcela.rotulo, parcela.acumulado, parcela.saldo_restante), ("única", 30, 0))
        self.assertEqual(parcela.termino, date(2027, 1, 8))
        self.assertEqual(listas_do_dia([registro], DIA), ([parcela], [], [parcela]))
        self.assertEqual(listas_do_dia([registro], date(2027, 1, 8)), ([], [], [parcela]))
        self.assertEqual(listas_do_dia([registro], date(2027, 1, 9)), ([], [parcela], []))
        self.assertFalse(registro.alertas)

    def test_duas_parcelas_de_quinze(self):
        registro = pessoa((15, DIA, "25/12/2026"), (15, "25/12/2026", "09/01/2027"), VAZIO)
        primeira, segunda = registro.parcelas
        self.assertEqual(listas_do_dia([registro], date(2026, 12, 25)), ([segunda], [primeira], [segunda]))
        self.assertEqual([(p.rotulo, p.acumulado, p.saldo_restante) for p in registro.parcelas],
                         [("1ª", 15, 15), ("2ª", 30, 0)])
        self.assertEqual(primeira.saldo_final, 0)
        self.assertFalse(registro.alertas)

    def test_tres_parcelas_de_dez(self):
        registro = pessoa((10, DIA, "20/12/2026"),
                          (10, "20/12/2026", "30/12/2026"),
                          (10, "30/12/2026", "09/01/2027"))
        self.assertEqual([(p.rotulo, p.acumulado, p.saldo_restante) for p in registro.parcelas],
                         [("1ª", 10, 20), ("2ª", 20, 10), ("3ª", 30, 0)])
        self.assertFalse(registro.alertas)

    def test_dispensa_altera_apenas_saldo_final(self):
        for valor in (3, 3.0, "3 dias"):
            with self.subTest(valor=valor):
                registro = pessoa((10, DIA, "20/12/2026"), (10, "20/12/2026", "30/12/2026"),
                                  VAZIO, dispensa=valor)
                primeira, segunda = registro.parcelas
                self.assertEqual((primeira.saldo_restante, segunda.saldo_restante), (20, 10))
                self.assertEqual((primeira.saldo_final, segunda.saldo_final, primeira.dispensa), (7, 7, 3))
                self.assertEqual(primeira.bloco.dias, 10)
                self.assertEqual(primeira.termino, date(2026, 12, 19))

    def test_intervalo_sobreposicao_excesso_e_saldo_negativo(self):
        registro = pessoa((15, DIA, "26/12/2026"), (15, "20/12/2026", "04/01/2027"),
                          (10, "04/01/2027", "14/01/2027"))
        for trecho in ("quantidade de dias informada", "datas sobrepostas", "passa de 30",
                       ALERTA_RESTANTE_NEGATIVO):
            self.assertTrue(any(trecho in a for a in registro.alertas), trecho)
        self.assertEqual(registro.parcelas[-1].saldo_final, -10)
        self.assertEqual(len(listas_do_dia([registro], DIA)[0]), 1)

    def test_lacuna_bloco_parcial_datas_e_dias_invalidos(self):
        registro = pessoa(VAZIO, (12, None, "31/02/2026"), (None, DIA, "20/12/2026"))
        for trecho in ("preencher a parcela anterior", "Faltam informações", "Falta a data de início",
                       "data de apresentação da 2ª parcela é inválida", "Informe 10, 15 ou 30"):
            self.assertTrue(any(trecho in a for a in registro.alertas), trecho)
        segunda, terceira = registro.parcelas
        self.assertEqual((segunda.rotulo, terceira.rotulo), ("2ª", "3ª"))
        self.assertIsNone(terceira.saldo_final)
        self.assertEqual(listas_do_dia([registro], DIA)[2], [terceira])

    def test_dispensa_negativa_ou_invalida(self):
        for valor in ("texto", -1):
            registro = pessoa((30, DIA, "09/01/2027"), VAZIO, VAZIO, dispensa=valor)
            self.assertIsNone(registro.parcelas[0].saldo_final)
            self.assertIn("Informe os descontos", registro.alertas[0])

    def test_saldo_negativo_causado_pela_dispensa(self):
        registro = pessoa((30, DIA, "09/01/2027"), VAZIO, VAZIO, dispensa="1 dia")
        self.assertEqual(registro.parcelas[0].saldo_final, -1)
        self.assertIn(ALERTA_RESTANTE_NEGATIVO, registro.alertas)

    def test_datas(self):
        self.assertEqual(ler_data(datetime(2026, 12, 10, 18)), DIA)
        self.assertEqual(ler_data("10/12/2026"), DIA)
        self.assertEqual(ler_data("2026-12-10"), DIA)
        self.assertIsNone(ler_data("2026-02-30"))
