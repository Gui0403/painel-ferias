import csv
import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

from ferias.infraestrutura import ColunasInvalidas, FonteTabela, ler_tabela


DIA = date(2026, 12, 10)


class TesteLeitura(unittest.TestCase):
    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        config_projeto = Path(__file__).resolve().parents[1] / "config.example.json"
        self.config = json.loads(config_projeto.read_text(encoding="utf-8"))
        self.config["aba"] = "Dados Fictícios"
        self.caminho_config = self.pasta / "config.json"

    def gravar_config(self, nome):
        self.config["arquivo"] = nome
        self.caminho_config.write_text(json.dumps(self.config), encoding="utf-8")

    def test_excel_somente_leitura(self):
        for extensao in (".xlsx", ".xlsm"):
            with self.subTest(extensao=extensao):
                arquivo = self.pasta / ("teste" + extensao)
                self.gravar_config(arquivo.name)
                pasta = Workbook()
                aba = pasta.active
                aba.title = self.config["aba"]
                aba.append(["Cabeçalho"] * 12)
                aba.append(["0002", "Exemplo Fictício", 15, DIA, date(2026, 12, 25)])
                pasta.save(arquivo)
                pasta.close()
                antes = arquivo.read_bytes()
                registro, = ler_tabela(self.caminho_config)
                self.assertEqual(registro.matricula, "0002")
                self.assertEqual(registro.parcelas[0].bloco.inicio, DIA)
                self.assertEqual(arquivo.read_bytes(), antes)

    def test_csv_posicoes_cabecalhos_repetidos_vazios_e_total(self):
        arquivo = self.pasta / "teste.csv"
        self.config.update(primeira_linha_dados=3, delimitador_csv=";")
        self.config["colunas"].update(matricula=2, nome=1)
        self.gravar_config(arquivo.name)
        with arquivo.open("w", newline="", encoding="utf-8-sig") as entrada:
            escritor = csv.writer(entrada, delimiter=";")
            escritor.writerows([["Título"], ["Cabeçalho"] * 12, [],
                                ["Exemplo Fictício", "0002", 10, "10/12/2026", "2026-12-20",
                                 "", "", "", "", "", "", "3 dias"], ["Total geral", "", 10]])
        antes = arquivo.read_bytes()
        registro, = ler_tabela(self.caminho_config)
        self.assertEqual((registro.linha, registro.matricula, registro.nome), (4, "0002", "Exemplo Fictício"))
        self.assertEqual(registro.parcelas[0].saldo_final, 17)
        self.assertEqual(arquivo.read_bytes(), antes)

    def test_arquivo_ausente_lista_candidatos(self):
        self.gravar_config("ausente.xlsx")
        (self.pasta / "extra.csv").touch()
        with self.assertRaisesRegex(FileNotFoundError, "ausente.xlsx.*extra.csv"):
            ler_tabela(self.caminho_config)

    def test_mapeamento_alem_das_colunas_disponiveis(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "config.json"
            arquivo = Path(pasta) / "exemplo.csv"
            arquivo.write_text("A,B,C,D,E,F,G,H,I,J,K,L\n", encoding="utf-8")
            blocos = [
                dict(zip(("dias", "inicio", "apresentacao"), colunas))
                for colunas in ("CDE", "FGH", "IJK")
            ]
            config = {"arquivo": arquivo.name, "colunas": {
                "matricula": "A", "nome": "B", "blocos": blocos, "dispensa": "M"
            }}
            with self.assertRaisesRegex(ValueError, "12 colunas.*posição 13"):
                ler_tabela(caminho, config=config)

    def test_selecao_persiste_e_falha_preserva_fonte_e_leitura(self):
        tabela_a = self.pasta / "A.csv"
        tabela_b = self.pasta / "b.csv"
        erro = self.pasta / "curta.csv"
        for caminho, nome in ((tabela_a, "Pessoa Fictícia A"), (tabela_b, "Pessoa Fictícia B")):
            with caminho.open("w", newline="", encoding="utf-8") as arquivo:
                escritor = csv.writer(arquivo)
                escritor.writerow(["Cabeçalho"] * 12)
                escritor.writerow(["001", nome, 10, "10/12/2026", "20/12/2026", "", "", "", "", "", "", ""])
        erro.write_text("Uma coluna\n", encoding="utf-8")
        (self.pasta / "~$oculto.xlsx").touch()
        (self.pasta / "outro.txt").touch()
        (self.pasta / "pasta.xlsx").mkdir()
        self.gravar_config(tabela_a.name)
        fonte = FonteTabela(self.caminho_config)
        self.assertEqual(fonte.listar(), ["A.csv", "b.csv", "curta.csv"])
        antes = [p.read_bytes() for p in (tabela_a, tabela_b, erro)]
        fonte.carregar()
        self.assertEqual(fonte.pessoas[0].nome, "Pessoa Fictícia A")
        fonte.carregar(tabela_b.name)
        self.assertEqual(fonte.pessoas[0].nome, "Pessoa Fictícia B")
        dados, horario = fonte.pessoas, fonte.ultima_leitura
        config = self.caminho_config.read_bytes()
        with self.assertRaises(ColunasInvalidas):
            fonte.carregar(erro.name)
        self.assertEqual((fonte.arquivo, fonte.ultima_leitura), (tabela_b.name, horario))
        self.assertIs(fonte.pessoas, dados)
        self.assertEqual(self.caminho_config.read_bytes(), config)
        reaberta = FonteTabela(self.caminho_config)
        reaberta.carregar()
        self.assertEqual(reaberta.arquivo, tabela_b.name)
        self.assertEqual([p.read_bytes() for p in (tabela_a, tabela_b, erro)], antes)
