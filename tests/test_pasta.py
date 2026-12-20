import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtWidgets import QApplication, QPushButton

import ferias
from ferias.infraestrutura import ColunasInvalidas, FonteTabela, PastaSemPlanilhas
from ferias.interface import PainelFerias
from ferias.pasta import Preferencias, listar_tabelas, pasta_trabalho, tabela_padrao
from tests.ficticio import ANOS, criar_pasta


RAIZ = Path(__file__).resolve().parents[1]


class TestePastaDeTrabalho(unittest.TestCase):
    def test_desenvolvimento_usa_a_pasta_do_projeto(self):
        self.assertEqual(pasta_trabalho(congelado=False), RAIZ)

    def test_congelado_usa_a_pasta_do_executavel(self):
        with TemporaryDirectory() as pasta:
            exe = Path(pasta) / "Férias" / "PainelFerias.exe"
            self.assertEqual(pasta_trabalho(congelado=True, executavel=str(exe), ambiente={}),
                             exe.parent.resolve())

    def test_appimage_usa_a_pasta_do_arquivo_appimage(self):
        with TemporaryDirectory() as pasta:
            imagem = Path(pasta) / "PainelFerias.AppImage"
            self.assertEqual(
                pasta_trabalho(congelado=True, executavel="/tmp/.mount_x/usr/bin/painel",
                               ambiente={"APPIMAGE": str(imagem)}),
                imagem.parent.resolve())


class TesteVarredura(unittest.TestCase):
    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)

    def test_ordena_por_ano_e_ignora_temporarios_ocultos_e_subpastas(self):
        for nome in ("Relação 2026.ods", "Ferias 2024.ods", "sem ano.csv", "Ferias 2025.xlsx",
                     "~$Ferias 2026.xlsx", ".~lock.Ferias 2026.ods#", ".oculta 2023.ods",
                     ".ferias-revisao.ods", "notas.txt"):
            (self.pasta / nome).touch()
        (self.pasta / "backups-ferias").mkdir()
        (self.pasta / "backups-ferias" / "Ferias 2026.ods").touch()
        (self.pasta / "pasta 2022.ods").mkdir()
        self.assertEqual(listar_tabelas(self.pasta),
                         ["Ferias 2024.ods", "Ferias 2025.xlsx", "Relação 2026.ods", "sem ano.csv"])

    @unittest.skipUnless(sys.platform == "win32", "atributo oculto só existe no Windows")
    def test_ignora_arquivo_com_atributo_oculto_no_windows(self):
        import ctypes
        oculto = self.pasta / "Ferias 2020.ods"
        oculto.touch()
        (self.pasta / "Ferias 2021.ods").touch()
        self.assertTrue(ctypes.windll.kernel32.SetFileAttributesW(str(oculto), 0x2))
        self.assertEqual(listar_tabelas(self.pasta), ["Ferias 2021.ods"])

    def test_padrao_e_o_ano_mais_recente(self):
        self.assertEqual(tabela_padrao(["Ferias 2024.ods", "Ferias 2026.ods", "sem ano.csv"]),
                         "Ferias 2026.ods")
        self.assertEqual(tabela_padrao(["b.csv", "a.csv"]), "b.csv")
        self.assertIsNone(tabela_padrao([]))


class TesteMapeamentoEmbutido(unittest.TestCase):
    def test_igual_ao_config_example(self):
        import json
        from ferias.infraestrutura import CONFIG_PADRAO
        exemplo = json.loads((RAIZ / "config.example.json").read_text(encoding="utf-8"))
        exemplo.pop("arquivo")
        self.assertEqual(CONFIG_PADRAO, exemplo)


class TesteFonteSemConfig(unittest.TestCase):
    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name) / "Férias"
        self.dados = Path(temporaria.name) / "perfil"
        self.preferencias = Preferencias(self.dados / "preferencias.json")

    def fonte(self):
        return FonteTabela(self.pasta / "config.json", self.preferencias)

    def test_tres_anos_sem_config_trocam_e_batem_com_o_esperado(self):
        criar_pasta(self.pasta)
        antes = sorted(p.name for p in self.pasta.iterdir())
        fonte = self.fonte()
        self.assertEqual(fonte.listar(), [f"Ferias {ano}.ods" for ano in ANOS])
        fonte.carregar()
        self.assertEqual(fonte.arquivo, "Ferias 2026.ods")
        for ano, (_, com_parcela) in ANOS.items():
            fonte.carregar(f"Ferias {ano}.ods")
            self.assertEqual(len(fonte.pessoas), com_parcela)
            self.assertTrue(all(p.parcelas[0].bloco.inicio.year == ano for p in fonte.pessoas))
        # Nenhum arquivo novo ao lado das planilhas (nem config.json).
        self.assertEqual(sorted(p.name for p in self.pasta.iterdir()), antes)

    def test_lembra_a_ultima_escolha_nas_preferencias(self):
        criar_pasta(self.pasta)
        self.fonte().carregar("Ferias 2024.ods")
        reaberta = self.fonte()
        reaberta.carregar()
        self.assertEqual(reaberta.arquivo, "Ferias 2024.ods")

    def test_preferencia_sem_permissao_nao_impede_abrir(self):
        criar_pasta(self.pasta)
        bloqueio = self.dados
        bloqueio.parent.mkdir(parents=True, exist_ok=True)
        bloqueio.write_text("um arquivo no lugar da pasta de dados")
        fonte = self.fonte()
        fonte.carregar("Ferias 2025.ods")
        self.assertEqual(fonte.arquivo, "Ferias 2025.ods")
        self.assertFalse(self.preferencias.lembrar_tabela(self.pasta, "Ferias 2025.ods"))

    def test_pasta_vazia_avisa_o_que_fazer(self):
        self.pasta.mkdir()
        with self.assertRaises(PastaSemPlanilhas) as erro:
            self.fonte().carregar()
        self.assertIn("mesma pasta das planilhas .ods", str(erro.exception))

    def test_arquivo_corrompido_preserva_a_leitura_anterior(self):
        criar_pasta(self.pasta)
        (self.pasta / "Ferias 2023.ods").write_bytes(b"isto nao e um ods")
        fonte = self.fonte()
        fonte.carregar("Ferias 2025.ods")
        dados = fonte.pessoas
        with self.assertRaises(Exception):
            fonte.carregar("Ferias 2023.ods")
        self.assertEqual(fonte.arquivo, "Ferias 2025.ods")
        self.assertIs(fonte.pessoas, dados)


class TesteInterfaceECredito(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["teste", "-platform", "offscreen"])

    def setUp(self):
        temporaria = TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.raiz = Path(temporaria.name)
        self.preferencias = Preferencias(self.raiz / "perfil" / "preferencias.json")

    def painel(self, pasta):
        janela = PainelFerias(pasta / "config.json", self.preferencias)
        self.addCleanup(janela.deleteLater)
        return janela

    def test_credito_e_versao(self):
        self.assertEqual(ferias.CREDITO, "Painel de Férias · Desenvolvido por Gui0403 (Martinez) · 2026")
        self.assertEqual(ferias.__version__, "1.0.0")
        janela = self.painel(self.raiz)
        self.assertEqual(janela.credito.text(), ferias.CREDITO)
        self.assertTrue(any(b.text() == "Sobre" for b in janela.statusBar().findChildren(QPushButton)))
        sobre = janela.texto_sobre()
        for trecho in ("Painel de Férias", "1.0.0", "2026", "Gui0403 (Martinez)", "MIT"):
            self.assertIn(trecho, sobre)

    def test_pasta_vazia_mostra_instrucao_e_botao(self):
        janela = self.painel(self.raiz / "vazia")
        (self.raiz / "vazia").mkdir()
        janela.atualizar()
        self.assertFalse(janela.vazio.isHidden())
        self.assertTrue(janela.erro.isHidden())
        self.assertIn("mesma pasta", janela.vazio_texto.text())
        self.assertTrue(any(b.text() == "Escolher outra pasta" for b in janela.vazio.findChildren(QPushButton)))

    def test_seletor_lista_os_anos_e_troca_sem_reiniciar(self):
        pasta = self.raiz / "Férias"
        criar_pasta(pasta)
        janela = self.painel(pasta)
        self.assertEqual([janela.seletor.itemText(i) for i in range(janela.seletor.count())],
                         [f"Ferias {ano}.ods" for ano in ANOS])
        self.assertEqual(janela.seletor.currentText(), "Ferias 2026.ods")
        janela.selecionar_fonte("Ferias 2024.ods")
        self.assertEqual(janela.fonte.arquivo, "Ferias 2024.ods")
        self.assertEqual(len(janela.fonte.pessoas), ANOS[2024][1])
        self.assertTrue(janela.erro.isHidden())


if __name__ == "__main__":
    unittest.main()
