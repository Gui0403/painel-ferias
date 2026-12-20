"""Pasta de trabalho, varredura de planilhas e preferências do usuário."""

import json
import os
import re
import stat
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile


FORMATOS = {".xlsx", ".xlsm", ".csv", ".ods"}
PREFIXOS_IGNORADOS = ("~$", ".~lock.", ".ferias-", ".")
ANO = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


def pasta_trabalho(*, congelado=None, executavel=None, ambiente=None):
    """Pasta onde estão as planilhas: a do executável, ou a do projeto em desenvolvimento."""
    ambiente = os.environ if ambiente is None else ambiente
    congelado = getattr(sys, "frozen", False) if congelado is None else congelado
    if congelado:
        # Numa AppImage, o executável roda de um ponto de montagem temporário.
        appimage = ambiente.get("APPIMAGE")
        if appimage:
            return Path(appimage).resolve().parent
        return Path(executavel or sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def _oculto(item):
    if item.name.startswith(PREFIXOS_IGNORADOS):
        return True
    atributos = getattr(item.stat(), "st_file_attributes", 0)
    return bool(atributos & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0))


def ano_do_nome(nome):
    encontrados = ANO.findall(nome)
    return int(encontrados[-1]) if encontrados else None


def ordem(nome):
    ano = ano_do_nome(nome)
    return (ano is None, ano or 0, nome.casefold(), nome)


def listar_tabelas(pasta):
    """Planilhas da pasta, sem subpastas, links, temporários de editores ou ocultos."""
    nomes = []
    for item in Path(pasta).iterdir():
        try:
            if (item.is_file() and not item.is_symlink() and item.suffix.lower() in FORMATOS
                    and not _oculto(item)):
                nomes.append(item.name)
        except OSError:
            continue
    return sorted(nomes, key=ordem)


def tabela_padrao(nomes):
    """Sem preferência, abre o ano mais recente; sem ano no nome, a primeira da lista."""
    com_ano = [nome for nome in nomes if ano_do_nome(nome) is not None]
    if com_ano:
        return max(com_ano, key=ordem)
    return nomes[0] if nomes else None


def pasta_dados():
    """Pasta de dados do usuário, fora da pasta das planilhas."""
    escolhida = os.environ.get("PAINEL_FERIAS_DADOS")
    return Path(escolhida) if escolhida else Path.home() / ".painel-ferias"


def _chave(pasta):
    return os.path.normcase(str(Path(pasta).resolve()))


class Preferencias:
    """Lembra a última planilha e a pasta alternativa. Falhas de gravação são ignoradas."""

    def __init__(self, arquivo=None):
        self.arquivo = Path(arquivo) if arquivo else pasta_dados() / "preferencias.json"

    def _ler(self):
        try:
            dados = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def _valor(self, grupo, pasta):
        valores = self._ler().get(grupo)
        valor = valores.get(_chave(pasta)) if isinstance(valores, dict) else None
        return valor if isinstance(valor, str) else None

    def _gravar(self, grupo, pasta, valor):
        temporario = None
        try:
            dados = self._ler()
            if not isinstance(dados.get(grupo), dict):
                dados[grupo] = {}
            dados[grupo][_chave(pasta)] = valor
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile("w", encoding="utf-8", dir=self.arquivo.parent,
                                    suffix=".tmp", delete=False) as saida:
                temporario = Path(saida.name)
                json.dump(dados, saida, ensure_ascii=False, indent=2)
            temporario.replace(self.arquivo)
            return True
        except OSError:
            return False
        finally:
            if temporario is not None:
                temporario.unlink(missing_ok=True)

    def tabela(self, pasta):
        return self._valor("tabelas", pasta)

    def lembrar_tabela(self, pasta, nome):
        return self._gravar("tabelas", pasta, nome)

    def pasta_alternativa(self, pasta):
        valor = self._valor("pastas", pasta)
        return Path(valor) if valor else None

    def lembrar_pasta(self, pasta, escolhida):
        return self._gravar("pastas", pasta, str(Path(escolhida).resolve()))
