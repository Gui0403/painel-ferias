import json
import unittest
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_STORED, ZipFile

from ferias.apresentacao import preparar_painel
from ferias.infraestrutura import AbaAusente, ColunasInvalidas, FonteTabela, ler_tabela
from ferias.ods import OFFICE, TABLE, TEXT


def celula(linha, valor=None, *, formula=None, repeticoes=1, coberta=False):
    elemento = SubElement(linha, TABLE + ("covered-table-cell" if coberta else "table-cell"))
    if repeticoes != 1:
        elemento.set(TABLE + "number-columns-repeated", str(repeticoes))
    if formula is not None:
        elemento.set(TABLE + "formula", formula)
    if isinstance(valor, date):
        elemento.set(OFFICE + "value-type", "date")
        elemento.set(OFFICE + "date-value", valor.isoformat())
    elif isinstance(valor, int):
        elemento.set(OFFICE + "value-type", "float")
        elemento.set(OFFICE + "value", str(valor))
    elif isinstance(valor, str):
        elemento.set(OFFICE + "value-type", "string")
        SubElement(elemento, TEXT + "p").text = valor
    return elemento


def adicionar_pessoa(aba, nome, parcelas, desconto=0, recompensa=0):
    linha = SubElement(aba, TABLE + "table-row")
    celula(linha, "Grupo fictício")
    celula(linha, nome)
    celula(linha)
    for dias, inicio, fim in parcelas:
        celula(linha, dias)
        celula(linha, inicio)
        # As fórmulas são deliberadamente diferentes dos valores gravados.
        celula(linha, fim, formula="of:=1+1")
    celula(linha, repeticoes=9 - 3 * len(parcelas) + 25)
    celula(linha, desconto, formula="of:=999")
    celula(linha, repeticoes=25)
    celula(linha, recompensa, formula="of:=999")


def criar_ods(caminho, *, aba="dados", com_recompensa=True):
    documento = Element(OFFICE + "document-content")
    documento.set("xmlns:of", "urn:oasis:names:tc:opendocument:xmlns:of:1.2")
    corpo = SubElement(documento, OFFICE + "body")
    planilhas = SubElement(corpo, OFFICE + "spreadsheet")
    relatorio = SubElement(planilhas, TABLE + "table", {TABLE + "name": "relatorio"})
    celula(SubElement(relatorio, TABLE + "table-row"), "#REF!", formula="of:=[.A0]")
    dados = SubElement(planilhas, TABLE + "table", {TABLE + "name": aba})
    celula(SubElement(dados, TABLE + "table-row"), "Título geral")
    celula(SubElement(dados, TABLE + "table-row"), 1, repeticoes=64)
    cabecalhos = SubElement(dados, TABLE + "table-header-rows")
    linha = SubElement(cabecalhos, TABLE + "table-row")
    celula(linha, "Cabeçalho geral").set(TABLE + "number-columns-spanned", "12")
    celula(linha, repeticoes=11, coberta=True)
    celula(SubElement(cabecalhos, TABLE + "table-row"), "Campos", repeticoes=64)

    d = lambda mes, dia: date(2026, mes, dia)
    adicionar_pessoa(dados, "Pessoa Fictícia A", [(30, d(1, 1), d(1, 31))], recompensa=4)
    # Linha de pessoa sem parcela, embora a fórmula de apresentação tenha cache.
    adicionar_pessoa(dados, "Pessoa Fictícia Sem Parcela", [(0, None, d(1, 1))], recompensa=2)
    vazio = SubElement(dados, TABLE + "table-row", {TABLE + "number-rows-repeated": "3"})
    celula(vazio, repeticoes=16384)
    adicionar_pessoa(dados, "Pessoa Fictícia B", [(15, d(1, 1), d(1, 16)), (15, d(2, 1), d(2, 16))])
    adicionar_pessoa(dados, "Pessoa Fictícia C", [(10, d(1, 1), d(1, 11)), (10, d(2, 1), d(2, 11)),
                                                  (10, d(3, 1), d(3, 11))])
    adicionar_pessoa(dados, "Pessoa Fictícia D", [(15, d(1, 1), d(1, 17))], desconto=3, recompensa=7)
    vazio = SubElement(dados, TABLE + "table-row", {TABLE + "number-rows-repeated": "1000000"})
    celula(vazio, repeticoes=16384)

    if not com_recompensa:
        for linha in dados.iter(TABLE + "table-row"):
            for filho in list(linha):
                if filho.get(TABLE + "number-columns-repeated") == "64":
                    filho.set(TABLE + "number-columns-repeated", "63")
                elif filho is linha[-1] and filho.get(TABLE + "formula") == "of:=999":
                    linha.remove(filho)
    with ZipFile(caminho, "w") as pacote:
        pacote.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet", ZIP_STORED)
        pacote.writestr("content.xml", tostring(documento, encoding="utf-8", xml_declaration=True))


class TesteODS(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.config = self.pasta / "config.json"
        exemplo = Path(__file__).resolve().parents[1] / "config.example.json"
        self.config.write_bytes(exemplo.read_bytes())
        self.ods = self.pasta / "ficticio.ods"
        criar_ods(self.ods)

    def ler_ods(self, arquivo):
        config = json.loads(self.config.read_text(encoding="utf-8-sig"))
        config["arquivo"] = arquivo.name
        return ler_tabela(self.config, config=config)

    def test_le_aba_dados_e_cache_sem_mudar_bytes(self):
        antes = sha256(self.ods.read_bytes()).digest()
        pessoas = self.ler_ods(self.ods)
        self.assertEqual([p.linha for p in pessoas], [5, 10, 11, 12])
        self.assertTrue(all(not p.matricula for p in pessoas))
        self.assertEqual([[p.bloco.dias for p in pessoa.parcelas] for pessoa in pessoas],
                         [[30], [15, 15], [10, 10, 10], [15]])
        self.assertEqual(pessoas[0].parcelas[0].rotulo, "única")
        self.assertEqual(pessoas[0].parcelas[0].termino, date(2026, 1, 30))
        self.assertEqual(pessoas[0].saldo_final, 0)
        self.assertEqual(pessoas[0].recompensa, 4)
        self.assertEqual(pessoas[-1].dispensa, 3)
        self.assertEqual(pessoas[-1].recompensa, 7)
        self.assertEqual(pessoas[-1].saldo_final, 12)
        self.assertIn("As datas da 1ª parcela não correspondem à quantidade de dias informada.",
                      pessoas[-1].alertas)
        painel = preparar_painel(pessoas, date(2026, 1, 17))
        self.assertEqual(len(painel.movimentos[1]), 1)
        self.assertEqual(painel.movimentos[1][0][2], "Descontos: 3 dias · Restante: 12 dias · Recompensa: 7 dias")
        self.assertFalse(preparar_painel(pessoas, date(2026, 1, 18)).movimentos[1])
        unico = preparar_painel(pessoas[:1], date(2026, 1, 31)).movimentos[1][0]
        self.assertEqual(unico[2], "Restante: 0 dias · Recompensa: 4 dias")
        self.assertEqual(sha256(self.ods.read_bytes()).digest(), antes)

    def test_seletor_escolhe_perfil_e_preserva_leitura_quando_falha(self):
        csv = self.pasta / "ficticio.csv"
        csv.write_text("A,B,C,D,E,F,G,H,I,J,K,L\n01,Pessoa CSV,10,2026-01-01,2026-01-11,,,,,,,\n",
                       encoding="utf-8")
        sem_aba = self.pasta / "sem-aba.ods"
        criar_ods(sem_aba, aba="outra")
        sem_coluna = self.pasta / "sem-coluna.ods"
        criar_ods(sem_coluna, com_recompensa=False)
        (self.pasta / ".~lock.ficticio.ods").touch()

        fonte = FonteTabela(self.config)
        self.assertEqual(fonte.listar(), ["ficticio.csv", "ficticio.ods", "sem-aba.ods", "sem-coluna.ods"])
        fonte.carregar(csv.name)
        self.assertEqual(fonte.pessoas[0].nome, "Pessoa CSV")
        fonte.carregar(self.ods.name)
        anterior = fonte.pessoas
        config = self.config.read_bytes()
        ausente = self.pasta / "ausente.ods"
        for arquivo, tipo in ((sem_aba, AbaAusente), (sem_coluna, ColunasInvalidas), (ausente, FileNotFoundError)):
            with self.subTest(arquivo=arquivo.name), self.assertRaises(tipo):
                fonte.carregar(arquivo.name)
        self.assertEqual(fonte.arquivo, self.ods.name)
        self.assertIs(fonte.pessoas, anterior)
        self.assertEqual(self.config.read_bytes(), config)
        fonte.carregar(csv.name)
        self.assertEqual(fonte.pessoas[0].nome, "Pessoa CSV")
