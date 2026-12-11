"""Configuração e leitura local de planilhas em modo somente leitura."""

import csv
import json
import re
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from .dominio import processar_pessoa, texto


FORMATOS = {".xlsx", ".xlsm", ".csv"}


class AbaAusente(ValueError):
    """A tabela não tem a aba indicada nas configurações."""


class ColunasInvalidas(ValueError):
    """As colunas configuradas não correspondem à tabela."""


def listar_tabelas(pasta):
    return sorted((
        item.name for item in pasta.iterdir()
        if item.is_file() and item.suffix.lower() in FORMATOS and not item.name.startswith("~$")
    ), key=lambda nome: (nome.casefold(), nome))


def indice_coluna(coluna):
    if type(coluna) is int and coluna > 0:
        return coluna - 1
    if isinstance(coluna, str) and re.fullmatch(r"[A-Za-z]+", coluna):
        posicao = 0
        for letra in coluna.upper():
            posicao = posicao * 26 + ord(letra) - ord("A") + 1
        return posicao - 1
    raise ColunasInvalidas("Colunas devem ser letras ou posições inteiras a partir de 1.")


def linhas_da_tabela(arquivo, config):
    if arquivo.suffix.lower() == ".csv":
        with arquivo.open(encoding=config.get("codificacao_csv", "utf-8-sig"), newline="") as entrada:
            yield from csv.reader(entrada, delimiter=config.get("delimitador_csv", ","))
        return

    try:
        from openpyxl import load_workbook
    except ImportError as erro:
        raise ValueError("Instale openpyxl com python -m pip install openpyxl.") from erro
    pasta = load_workbook(arquivo, read_only=True, data_only=True)
    try:
        if config["aba"] not in pasta.sheetnames:
            raise AbaAusente(f"Aba {config['aba']!r} não encontrada. Abas: {', '.join(pasta.sheetnames)}.")
        yield from pasta[config["aba"]].iter_rows(values_only=True)
    finally:
        pasta.close()


def ler_config(caminho_config):
    config = json.loads(caminho_config.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("O config.json deve conter um objeto com a configuração da tabela.")
    return config


def salvar_config(caminho_config, config):
    temporario = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=caminho_config.parent,
                                suffix=".tmp", delete=False) as arquivo:
            temporario = Path(arquivo.name)
            json.dump(config, arquivo, ensure_ascii=False, indent=2)
            arquivo.write("\n")
        temporario.replace(caminho_config)
    finally:
        if temporario is not None:
            temporario.unlink(missing_ok=True)


def ler_tabela(caminho_config=Path("config.json"), *, config=None):
    if config is None:
        config = ler_config(caminho_config)
    nome = config["arquivo"]
    if not isinstance(nome, str) or not nome or Path(nome).name != nome:
        raise ValueError("Informe em 'arquivo' somente o nome exato da tabela na pasta da configuração.")
    arquivo = caminho_config.parent / nome
    if not arquivo.is_file():
        encontrados = listar_tabelas(caminho_config.parent)
        raise FileNotFoundError(
            f"Tabela {nome!r} não encontrada. Ajuste 'arquivo' em {caminho_config.name}. "
            f"Planilhas na pasta: {', '.join(encontrados) or 'nenhuma'}."
        )
    if arquivo.suffix.lower() not in FORMATOS:
        raise ValueError("Formato inválido. Use .xlsx, .xlsm ou .csv.")
    colunas = config["colunas"]
    blocos = colunas["blocos"]
    if len(blocos) != 3:
        raise ColunasInvalidas("Configure exatamente três blocos de parcela.")
    posicoes = [indice_coluna(colunas[campo]) for campo in ("matricula", "nome", "dispensa")]
    posicoes.extend(indice_coluna(bloco[campo])
                    for bloco in blocos for campo in ("dias", "inicio", "apresentacao"))
    if len(set(posicoes)) != len(posicoes):
        raise ColunasInvalidas("Use uma coluna distinta por campo.")
    primeira = config.get("primeira_linha_dados", 2)
    if type(primeira) is not int or primeira < 1:
        raise ColunasInvalidas("'primeira_linha_dados' deve ser um inteiro positivo.")

    pessoas = []
    largura = 0
    with closing(linhas_da_tabela(arquivo, config)) as linhas:
        for numero, linha in enumerate(linhas, 1):
            largura = max(largura, len(linha))
            if numero < primeira:
                continue
            valores = [linha[i] if i < len(linha) else None for i in posicoes]
            matricula, nome, dispensa, *campos = valores
            if not any(map(texto, valores)):
                continue
            if any(re.fullmatch(r"totais|total(?:\s+geral)?\s*:?", texto(v), re.IGNORECASE)
                   for v in (matricula, nome)):
                continue
            pessoas.append(processar_pessoa(
                numero, matricula, nome, (campos[i:i + 3] for i in range(0, 9, 3)), dispensa,
            ))
    if largura and max(posicoes) >= largura:
        raise ColunasInvalidas(
            f"Mapeamento incompatível: a tabela tem {largura} colunas, "
            f"mas a configuração aponta para a posição {max(posicoes) + 1}."
        )
    return pessoas


class FonteTabela:
    """Só troca a leitura em memória após validar e persistir a fonte escolhida."""

    def __init__(self, caminho_config):
        self.caminho_config = caminho_config
        self.arquivo = None
        self.pessoas = None
        self.ultima_leitura = None

    def listar(self):
        return listar_tabelas(self.caminho_config.parent)

    def carregar(self, escolha=None):
        config = ler_config(self.caminho_config)
        anterior = config["arquivo"]
        if escolha is not None:
            if escolha not in self.listar():
                raise FileNotFoundError(escolha)
            config["arquivo"] = escolha
        pessoas = ler_tabela(self.caminho_config, config=config)
        if config["arquivo"] != anterior:
            salvar_config(self.caminho_config, config)
        self.arquivo = config["arquivo"]
        self.pessoas = pessoas
        self.ultima_leitura = datetime.now()
