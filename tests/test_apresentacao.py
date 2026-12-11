import unittest
from datetime import date

from ferias.apresentacao import PERIODOS, filtrar_pessoas, preparar_painel
from ferias.dominio import processar_pessoa


DIA = date(2026, 12, 10)
VAZIO = (None, None, None)


def pessoa(nome, *blocos, dispensa=None):
    return processar_pessoa(2, "MATRICULA-001", nome, blocos, dispensa)


class TesteApresentacao(unittest.TestCase):
    def setUp(self):
        self.entrada = pessoa("Íris Fictícia", (10, DIA, "20/12/2026"), VAZIO, VAZIO, dispensa="3 dias")
        self.retorno = pessoa("Pessoa de Exemplo", (30, "10/11/2026", DIA), VAZIO, VAZIO, dispensa=1)
        self.pessoas = [self.entrada, self.retorno]

    def test_busca_parcial_sem_distinguir_acentos_ou_caixa(self):
        self.assertEqual(filtrar_pessoas(self.pessoas, "  IRIS  "), [self.entrada])
        self.assertEqual(filtrar_pessoas(self.pessoas, "MATRICULA-001"), [])
        self.assertEqual(filtrar_pessoas(self.pessoas, " "), self.pessoas)
        self.assertEqual(filtrar_pessoas(self.pessoas, "desconhecido"), [])

    def test_busca_filtra_as_listas_e_os_alertas(self):
        painel = preparar_painel(self.pessoas, DIA, "iris")
        self.assertEqual(tuple(map(len, painel.movimentos)), (1, 0))
        self.assertEqual(painel.alertas, [])
        self.assertEqual(preparar_painel(self.pessoas, DIA, "exemplo").alertas, [
            ("Pessoa de Exemplo", "Restante negativo: -1 dia. Confira parcelas e descontos.")
        ])

    def test_apresentacao_das_datas_parcela_e_saldos(self):
        painel = preparar_painel(self.pessoas, DIA)
        (entrada,), (retorno,) = painel.movimentos
        self.assertEqual(entrada, (
            "Íris Fictícia — Parcela 1ª de 10 dias",
            "10/12/2026 a 19/12/2026 · Apresentação 20/12/2026",
            "Descontos: 3 dias · Restante: 17 dias",
        ))
        self.assertIn("Parcela única de 30 dias", retorno[0])
        self.assertEqual(retorno[2], "Descontos: 1 dia · Restante: -1 dia")
        self.assertNotIn("MATRICULA-001", repr(painel))

    def test_ultima_parcela_de_blocos_com_datas_distintas(self):
        cenarios = (
            ([(15, "10/11/2026", "25/11/2026"), (15, "25/11/2026", DIA), VAZIO], "2ª"),
            ([(10, "10/11/2026", "20/11/2026"), (10, "20/11/2026", "30/11/2026"),
              (10, "30/11/2026", DIA)], "3ª"),
        )
        for blocos, rotulo in cenarios:
            with self.subTest(parcela=rotulo):
                registro = pessoa("Exemplo Fictício", *blocos)
                painel = preparar_painel([registro], DIA, "exemplo")
                entrando, retornando = painel.movimentos
                self.assertEqual((entrando, painel.alertas), ([], []))
                (titulo, _, saldos), = retornando
                self.assertIn(f"Parcela {rotulo}", titulo)
                self.assertEqual(saldos, "Restante: 0 dias")
                self.assertEqual(painel.situacao[1], [("Exemplo Fictício", "Restante: 0 dias")])

    def test_periodos_incluem_limites_do_calendario(self):
        pessoas = self.pessoas + [
            pessoa("Dezembro", (10, "01/12/2026", "11/12/2026")),
            pessoa("Começo da semana", (10, "07/12/2026", "17/12/2026")),
            pessoa("Fim da semana", (10, "03/12/2026", "13/12/2026")),
            pessoa("Segunda seguinte", (10, "14/12/2026", "24/12/2026")),
            pessoa("Fora do mês", (10, "01/01/2027", "11/01/2027")),
        ]
        for periodo, descricao, contagens in (
            (PERIODOS[0], "10/12/2026", (1, 1)),
            (PERIODOS[1], "Semana de 07/12/2026 a 13/12/2026", (2, 3)),
            (PERIODOS[2], "Dezembro de 2026", (5, 6)),
        ):
            with self.subTest(periodo=periodo):
                painel = preparar_painel(pessoas, DIA, periodo=periodo)
                self.assertEqual(painel.intervalo, descricao)
                self.assertEqual(tuple(map(len, painel.movimentos)), contagens)
        filtrado = preparar_painel(pessoas, DIA, "semana", PERIODOS[1])
        self.assertEqual(tuple(map(len, filtrado.movimentos)), (1, 1))

    def test_situacao_usa_data_selecionada_e_exclui_meio_e_restante_negativo(self):
        pessoas = [
            pessoa("Sem parcelas", VAZIO, VAZIO, VAZIO),
            pessoa("No futuro", (30, "11/12/2026", "10/01/2027")),
            pessoa("Terminou com desconto", (15, "25/11/2026", DIA), dispensa=15),
            pessoa("Finalizou só uma parte", (15, "25/11/2026", DIA)),
            pessoa("Ainda em férias", (30, "01/12/2026", "31/12/2026")),
            pessoa("Tem mais uma parcela futura", (15, "25/11/2026", DIA),
                   (15, "21/12/2026", "05/01/2027")),
            pessoa("Desconto acima do limite", (30, "10/11/2026", DIA), dispensa=3),
        ]
        painel = preparar_painel(pessoas, DIA, periodo=PERIODOS[2])
        self.assertEqual([titulo for titulo, _ in painel.situacao[0]], ["Sem parcelas", "No futuro"])
        self.assertEqual(painel.situacao[1], [("Terminou com desconto", "Descontos: 15 dias · Restante: 0 dias")])
        self.assertEqual(painel.alertas, [
            ("Desconto acima do limite", "Restante negativo: -3 dias. Confira parcelas e descontos.")
        ])
        filtrado = preparar_painel(pessoas, DIA, "futuro")
        self.assertEqual([titulo for titulo, _ in filtrado.situacao[0]], ["No futuro"])
        self.assertEqual(filtrado.situacao[1], [])

    def test_alerta_de_sobreposicao_em_linguagem_simples(self):
        registro = pessoa("Lia Fictícia", (15, "01/12/2026", "16/12/2026"),
                          (15, "10/12/2026", "25/12/2026"))
        painel = preparar_painel([registro], DIA)
        self.assertEqual(painel.alertas, [
            ("Lia Fictícia", "1ª parcela e 2ª parcela com datas sobrepostas.")
        ])

    def test_apresentacao_divergente_mostra_datas_e_dias(self):
        registro = pessoa("Aline Fictícia", (15, "10/01/2027", "26/01/2027"))
        self.assertEqual(preparar_painel([registro], DIA).alertas, [
            ("Aline Fictícia", "1ª parcela com apresentação divergente: início em 10/01/2027, "
             "15 dias, apresentação registrada em 26/01/2027; o esperado seria 25/01/2027.")
        ])

    def test_nome_vazio_tem_linha_apenas_como_referencia(self):
        registro = processar_pessoa(8, "FICT-008", "  ", [(30, DIA, "09/01/2027")], 3)
        self.assertEqual(preparar_painel([registro], DIA, "sem nome").alertas, [
            ("Pessoa sem nome na tabela", "Restante negativo: -3 dias. Confira parcelas e descontos.",
             "Linha 8 na tabela.")
        ])

    def test_ordena_por_nome_e_tipo_e_diferencia_homonimos(self):
        zelia = pessoa("Zélia Fictícia", (30, DIA, "10/01/2027"), dispensa=3)
        ana_marco = pessoa("Ana Fictícia", (30, "01/03/2027", "31/03/2027"), dispensa=3)
        ana_janeiro = pessoa("Ana Fictícia", (30, "01/01/2027", "31/01/2027"), dispensa=3)
        alertas = preparar_painel([zelia, ana_marco, ana_janeiro], DIA).alertas
        self.assertEqual([nome for nome, _ in alertas],
                         ["Ana Fictícia", "Ana Fictícia", "Zélia Fictícia", "Zélia Fictícia"])
        self.assertIn("1ª parcela: início 01/01/2027", alertas[0][1])
        self.assertIn("1ª parcela: início 01/03/2027", alertas[1][1])
        self.assertIn("apresentação divergente", alertas[2][1])
        self.assertTrue(alertas[3][1].startswith("Restante negativo:"))

