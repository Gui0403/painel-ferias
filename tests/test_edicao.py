"""Gravações exclusivamente em tabelas fictícias em pastas temporárias."""

import json
import os
import unittest
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook

from ferias.edicao import Conflito, ErroEdicao, prever
from ferias.gravacao import _registro, abrir_edicao, desfazer, salvar
from ferias.infraestrutura import FonteTabela, ler_tabela
from ferias.ods import TABLE
from tests.test_ods import criar_ods


VAZIO = ("", "")
NOVOS = [("15", "02/04/2027"), VAZIO, VAZIO]
INICIO = date(2027, 4, 2)
FIM = date(2027, 4, 17)


def criar_editavel(arquivo):
    criar_ods(arquivo)
    with ZipFile(arquivo) as pacote:
        raiz = ET.fromstring(pacote.read("content.xml"))
    raiz.set("xmlns:of", "urn:oasis:names:tc:opendocument:xmlns:of:1.2")
    aba = list(raiz.iter(TABLE + "table"))[1]
    registro = list(aba.iter(TABLE + "table-row"))[4]
    registro[3].set(TABLE + "style-name", "dias")
    del registro[5].attrib[TABLE + "formula"]
    with ZipFile(arquivo, "w") as pacote:
        pacote.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        pacote.writestr("content.xml", ET.tostring(raiz, encoding="utf-8"))
        pacote.writestr("styles.xml", b"<styles/>")
        pacote.writestr("Pictures/teste.bin", b"123")


def criar_excel(arquivo, formula=False):
    livro = Workbook()
    aba = livro.active
    aba.title = "Férias"
    aba.append(["Campo"] * 12)
    aba.append(["", "Pessoa Fictícia", 10, INICIO, "=D2+C2" if formula else date(2027, 4, 12)])
    aba["C2"].number_format = "0.00"
    aba.column_dimensions["C"].width = 24
    aba["N2"] = "=2+2"
    livro.create_sheet("Outra")["A1"] = "=1+1"
    livro.save(arquivo)
    livro.close()


class TesteEdicao(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        privado = patch("ferias.gravacao.Path.home", return_value=self.pasta / "usuario")
        privado.start()
        self.addCleanup(privado.stop)
        self.arquivo = self.pasta / "teste.ods"
        self.backups = self.pasta / "backups-ferias"
        self.config = self.pasta / "config.json"
        self.config.write_bytes((Path(__file__).resolve().parents[1] / "config.example.json").read_bytes())
        self.fonte = FonteTabela(self.config)
        criar_editavel(self.arquivo)
        self.carregar()

    def carregar(self):
        self.fonte.carregar(self.arquivo.name)
        self.pessoa = self.fonte.pessoas[0]
        self.versao, self.formulas = abrir_edicao(self.fonte, self.pessoa)

    def gravar(self, campos=NOVOS, confirmar=False):
        return salvar(self.fonte, self.pessoa, campos, self.versao, confirmado=confirmar)

    def estado(self):
        pessoas = ler_tabela(self.config)
        return sha256(self.arquivo.read_bytes()).hexdigest(), len(pessoas), sum(len(p.parcelas) for p in pessoas)

    def test_ods_altera_dias_inicio_preserva_pacote_estilo_e_formulas(self):
        with ZipFile(self.arquivo) as z:
            xml = z.read("content.xml")
            outros = {n: z.read(n) for n in z.namelist() if n != "content.xml"}
        self.gravar()
        self.carregar()
        bloco = self.pessoa.parcelas[0].bloco
        self.assertEqual((bloco.dias, bloco.inicio, bloco.apresentacao), (15, INICIO, FIM))
        self.assertEqual((self.pessoa.saldo_final, self.pessoa.recompensa), (15, 4))
        with ZipFile(self.arquivo) as z:
            self.assertEqual(outros, {n: z.read(n) for n in z.namelist() if n != "content.xml"})
            novo = z.read("content.xml")
        self.assertEqual(novo[:novo.rindex(b"<", 0, novo.index(b'dias"'))],
                         xml[:xml.rindex(b"<", 0, xml.index(b'dias"'))])
        self.assertEqual(novo[novo.index(b'of:=999'):], xml[xml.index(b'of:=999'):])
        self.assertIn(b'xmlns:of=', novo)
        self.assertIn(b'style-name="dias"', novo)

    def test_separa_repeticao_limpa_parcela_e_remove_ultima_do_ods(self):
        self.gravar([*NOVOS[:1], ("15", "20/04/2027"), VAZIO])
        self.carregar()
        self.assertEqual(len(self.pessoa.parcelas), 2)
        self.assertEqual(self.pessoa.recompensa, 4)
        self.gravar(NOVOS, True)
        self.carregar()
        self.assertEqual(len(self.pessoa.parcelas), 1)
        self.gravar([VAZIO] * 3, True)
        self.assertEqual(self.estado()[1:], (3, 6))

    def test_bloqueios_de_campos_ordem_e_sobreposicao(self):
        antes = self.estado()
        for par in [("10", ""), ("", INICIO), ("0", INICIO), ("-2", INICIO),
                    ("1.5", INICIO), ("10", "31/04/2027")]:
            with self.subTest(par=par), self.assertRaises(ErroEdicao):
                self.gravar([par, VAZIO, VAZIO], True)
        for data, texto in [("10/04/2027", "sobrepostas"), ("02/03/2027", "ordem")]:
            with self.assertRaisesRegex(ErroEdicao, texto):
                self.gravar([NOVOS[0], ("10", data), VAZIO], True)
        self.assertEqual(self.estado(), antes)
        self.assertFalse(self.backups.exists())

    def test_restante_negativo_e_duracao_exigem_confirmacao(self):
        campos = [("31", INICIO), VAZIO, VAZIO]
        previa = prever(self.pessoa, campos)
        self.assertEqual(previa.pessoa.saldo_final, -1)
        self.assertTrue(any("negativo" in aviso for aviso in previa.avisos))
        self.assertTrue(any("10, 15 ou 30" in aviso for aviso in previa.avisos))
        with self.assertRaisesRegex(ErroEdicao, "Confirme"):
            self.gravar(campos)
        self.gravar(campos, True)
        self.assertEqual(ler_tabela(self.config)[0].saldo_final, -1)

    def test_backup_metadados_desfazer_e_backup_da_restauracao(self):
        antes = self.estado()
        backup = self.gravar()
        depois = self.estado()
        self.assertNotEqual(antes[0], depois[0])
        self.assertEqual(sha256((self.backups / backup).read_bytes()).hexdigest(), antes[0])
        self.assertEqual(self.fonte.listar(), [self.arquivo.name])
        self.assertFalse(list(self.backups.glob("*.json")))
        texto = _registro(self.arquivo).read_text(encoding="utf-8")
        meta = json.loads(texto)
        self.assertNotIn(self.pessoa.nome, texto)
        self.assertEqual((meta["antes"], meta["depois"], meta["linha"]), (antes[0], depois[0], 5))
        self.carregar()
        outro = desfazer(self.fonte)
        self.assertEqual(self.estado(), antes)
        self.assertNotEqual(backup, outro)
        self.assertEqual(sha256((self.backups / outro).read_bytes()).hexdigest(), depois[0])
        self.carregar()
        with self.assertRaises(ErroEdicao):
            desfazer(self.fonte)

    def test_arquivo_externo_bloqueia_antes_e_depois_de_abrir(self):
        tempo = self.versao[1]
        os.utime(self.arquivo, ns=(tempo, tempo + 10**9))
        with self.assertRaises(Conflito):
            abrir_edicao(self.fonte, self.pessoa)
        with ZipFile(self.arquivo, "a") as z:
            z.comment = b"externo"
        os.utime(self.arquivo, ns=(tempo, tempo))
        antes = self.estado()
        with self.assertRaises(Conflito):
            self.gravar()
        self.assertEqual(self.estado(), antes)

    def test_substituicao_bloqueada_preserva_sha_contagens_e_historico(self):
        self.gravar()
        self.carregar()
        antes = self.estado()
        trocar = os.replace

        def falha(origem, destino):
            if destino == self.arquivo:
                raise PermissionError()
            trocar(origem, destino)

        with patch("ferias.gravacao.os.replace", side_effect=falha), self.assertRaises(ErroEdicao):
            self.gravar([("10", INICIO), VAZIO, VAZIO])
        self.assertEqual(self.estado(), antes)
        self.assertFalse(list(self.pasta.glob(".ferias-*")))
        desfazer(self.fonte)
        self.assertEqual(ler_tabela(self.config)[0].parcelas[0].bloco.dias, 30)

    def test_releitura_incorreta_bloqueia_troca(self):
        antes = self.estado()
        with patch("ferias.gravacao.ler_tabela", side_effect=[self.fonte.pessoas, []]), self.assertRaisesRegex(ErroEdicao, "releitura"):
            self.gravar()
        self.assertEqual(self.estado(), antes)

    def test_backup_adulterado_e_mudanca_externa_bloqueiam_desfazer(self):
        backup = self.gravar()
        self.carregar()
        antes = self.estado()
        (self.backups / backup).write_bytes(b"danificado")
        with self.assertRaisesRegex(ErroEdicao, "backup"):
            desfazer(self.fonte)
        self.assertEqual(self.estado(), antes)
        with ZipFile(self.arquivo, "a") as z:
            z.comment = b"nova versao"
        self.carregar()
        with self.assertRaises(Conflito):
            desfazer(self.fonte)

    def test_formula_ods_bloqueia_apenas_bloco_envolvido(self):
        criar_ods(self.arquivo)
        self.carregar()
        self.assertEqual(self.formulas, {1: "F5"})
        antes = self.estado()
        with self.assertRaisesRegex(ErroEdicao, "F5"):
            self.gravar()
        self.assertEqual(self.estado(), antes)
        self.gravar([("30", "01/01/2026"), ("10", INICIO), VAZIO], True)
        self.carregar()
        self.assertEqual(self.formulas, {1: "F5"})

    def test_excel_dias_datas_estilo_outra_aba_e_formula(self):
        self.arquivo = self.pasta / "teste.xlsx"
        criar_excel(self.arquivo)
        self.carregar()
        self.gravar([("15", "01/04/2027"), ("15", "20/04/2027"), VAZIO])
        self.carregar()
        self.assertEqual(self.pessoa.parcelas[1].bloco.apresentacao, date(2027, 5, 5))
        livro = load_workbook(self.arquivo)
        self.assertEqual(livro.active["C2"].number_format, "0.00")
        self.assertEqual(livro.active.column_dimensions["C"].width, 24)
        self.assertEqual(livro.active["N2"].value, "=2+2")
        self.assertEqual(livro["Outra"]["A1"].value, "=1+1")
        livro.close()
        self.gravar(NOVOS, True)
        self.assertEqual(self.estado()[1:], (1, 1))

    def test_excel_formula_na_linha_bloqueia(self):
        self.arquivo = self.pasta / "teste.xlsx"
        criar_excel(self.arquivo, True)
        livro = load_workbook(self.arquivo)
        livro.active["C2"] = "=10"
        livro.save(self.arquivo)
        livro.close()
        self.fonte.carregar(self.arquivo.name)
        antes = self.estado()
        with self.assertRaisesRegex(ErroEdicao, "C2"):
            abrir_edicao(self.fonte, self.fonte.pessoas[0])
        with self.assertRaisesRegex(ErroEdicao, "C2"):
            salvar(self.fonte, self.fonte.pessoas[0], NOVOS, self.fonte.versao)
        self.assertEqual(self.estado(), antes)

    def test_csv_exato_com_backup_e_recusa_largura_incorreta(self):
        self.arquivo = self.pasta / "teste.csv"
        self.arquivo.write_bytes(b"A,B,C,D,E,F,G,H,I,J,K,L\r\n,Pessoa Ficticia,10,01/01/2026,11/01/2026,,,,,,,")
        self.carregar()
        backup = self.gravar()
        self.assertTrue((self.backups / backup).exists())
        self.assertIn(b"\r\n,Pessoa Ficticia,15,02/04/2027,17/04/2027", self.arquivo.read_bytes())
        self.arquivo.write_bytes(self.arquivo.read_bytes() + b",extra")
        with self.assertRaisesRegex(ErroEdicao, "somente leitura"):
            self.carregar()
        with self.assertRaisesRegex(ErroEdicao, "somente leitura"):
            salvar(self.fonte, self.pessoa, [("10", INICIO), VAZIO, VAZIO], self.fonte.versao)
