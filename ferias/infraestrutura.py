"""Configuração e leitura local de planilhas em modo somente leitura."""

import csv
import json
import re
from contextlib import closing
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from .dominio import ler_dias, processar_pessoa, texto
from .ods import AbaAusente, ValorCalculado, linhas_ods


FORMATOS = {".xlsx", ".xlsm", ".csv", ".ods"}


class ColunasInvalidas(ValueError):
    """As colunas configuradas não correspondem à tabela."""


def listar_tabelas(pasta):
    return sorted((
        item.name for item in pasta.iterdir()
        if item.is_file() and not item.is_symlink() and item.suffix.lower() in FORMATOS
        and not item.name.startswith(("~$", ".~lock.", ".ferias-"))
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


def linhas_da_tabela(arquivo, config, limite):
    extensao = arquivo.suffix.lower()
    if extensao == ".ods":
        yield from linhas_ods(arquivo, config["aba"], limite)
        return
    if extensao == ".csv":
        with arquivo.open(encoding=config.get("codificacao_csv", "utf-8-sig"), newline="") as entrada:
            for numero, linha in enumerate(csv.reader(entrada, delimiter=config.get("delimitador_csv", ",")), 1):
                yield numero, 1, linha
        return

    try:
        from openpyxl import load_workbook
    except ImportError as erro:
        raise ValueError("Instale openpyxl com python -m pip install openpyxl.") from erro
    pasta = load_workbook(arquivo, read_only=True, data_only=True)
    try:
        if config["aba"] not in pasta.sheetnames:
            raise AbaAusente(f"Aba {config['aba']!r} não encontrada. Abas: {', '.join(pasta.sheetnames)}.")
        for numero, linha in enumerate(pasta[config["aba"]].iter_rows(values_only=True), 1):
            yield numero, 1, linha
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


def valor_persistido(valor):
    return valor.valor if isinstance(valor, ValorCalculado) else valor


def parcelas_da_linha(linha, blocos, ods):
    for posicoes in blocos:
        dias, inicio, fim = (linha[i] if i < len(linha) else None for i in posicoes)
        dias, inicio = valor_persistido(dias), valor_persistido(inicio)
        apresentacao = valor_persistido(fim)
        # Uma fórmula de término pode ter resultado mesmo quando a parcela está vazia.
        if (ods and not texto(inicio) and (not texto(dias) or ler_dias(dias) == 0)
                and (isinstance(fim, ValorCalculado) or not texto(apresentacao))):
            yield None, None, None
        else:
            yield dias, inicio, apresentacao


def _arquivo_tabela(caminho_config, config):
    nome = config["arquivo"]
    if not isinstance(nome, str) or not nome or Path(nome).name != nome:
        raise ValueError("Informe em 'arquivo' somente o nome exato da tabela na pasta da configuração.")
    arquivo = caminho_config.parent / nome
    if arquivo.is_symlink() or arquivo.parent.resolve().name.casefold() == "backups-ferias":
        raise ValueError("Selecione uma planilha original na pasta do painel.")
    if not arquivo.is_file():
        encontrados = listar_tabelas(caminho_config.parent)
        raise FileNotFoundError(
            f"Tabela {nome!r} não encontrada. Ajuste 'arquivo' em {caminho_config.name}. "
            f"Planilhas na pasta: {', '.join(encontrados) or 'nenhuma'}."
        )
    if arquivo.suffix.lower() not in FORMATOS:
        raise ValueError("Formato inválido. Use .ods, .xlsx, .xlsm ou .csv.")
    return arquivo


def ler_tabela(caminho_config=Path("config.json"), *, config=None):
    if config is None:
        config = ler_config(caminho_config)
    arquivo = _arquivo_tabela(caminho_config, config)
    extensao = arquivo.suffix.lower()
    ods = extensao == ".ods"
    config = {**config, **config.get("por_formato", {}).get(extensao, {})}
    colunas = config.get("colunas")
    if not isinstance(colunas, dict):
        raise ColunasInvalidas("Falta a configuração das colunas da tabela.")
    blocos = colunas.get("blocos")
    if not isinstance(blocos, list) or len(blocos) != 3:
        raise ColunasInvalidas("Configure exatamente três blocos de parcela.")
    campos = {campo: indice_coluna(colunas[campo]) for campo in
              ("matricula", "nome", "dispensa", "recompensa", "p_grad", "unico") if campo in colunas}
    obrigatorios = ({"nome", "dispensa", "recompensa", "p_grad", "unico"}
                    if ods or "unico" in campos else {"nome", "dispensa", "matricula"})
    if obrigatorios - campos.keys():
        raise ColunasInvalidas("Falta uma posição obrigatória na configuração da tabela.")
    campos_parcela = ("dias", "inicio", "apresentacao")
    if any(not isinstance(bloco, dict) or not all(campo in bloco for campo in campos_parcela)
           for bloco in blocos):
        raise ColunasInvalidas("Cada parcela precisa das posições de dias, início e apresentação.")
    parcelas = [tuple(indice_coluna(bloco[campo]) for campo in campos_parcela) for bloco in blocos]
    posicoes = list(campos.values()) + [indice for parcela in parcelas for indice in parcela]
    if len(set(posicoes)) != len(posicoes):
        raise ColunasInvalidas("Use uma coluna distinta por campo.")
    primeira = config.get("primeira_linha_dados", 2)
    if type(primeira) is not int or primeira < 1:
        raise ColunasInvalidas("'primeira_linha_dados' deve ser um inteiro positivo.")

    pessoas = []
    largura = 0
    with closing(linhas_da_tabela(arquivo, config, max(posicoes) + 1)) as linhas:
        for numero, repeticoes, linha in linhas:
            largura = max(largura, len(linha))
            if numero + repeticoes <= primeira:
                continue
            valores = {campo: valor_persistido(linha[i]) if i < len(linha) else None
                       for campo, i in campos.items()}
            matricula, nome = valores.get("matricula"), valores["nome"]
            blocos_lidos = tuple(parcelas_da_linha(linha, parcelas, ods))
            tem_parcela = any(texto(valor) for bloco in blocos_lidos for valor in bloco)
            if not tem_parcela and (ods or not any(map(texto, valores.values()))):
                continue
            if any(re.fullmatch(r"totais|total(?:\s+geral)?\s*:?", texto(v), re.IGNORECASE)
                   for v in (matricula, nome)):
                continue
            for numero_dados in range(max(numero, primeira), numero + repeticoes):
                pessoas.append(processar_pessoa(
                    numero_dados, matricula, nome, blocos_lidos, valores["dispensa"],
                    valor_recompensa=valores.get("recompensa"), unico=valores.get("unico"),
                ))
    if (ods or largura) and max(posicoes) >= largura:
        raise ColunasInvalidas(
            f"Mapeamento incompatível: a tabela tem {largura} colunas, "
            f"mas a configuração aponta para a posição {max(posicoes) + 1}."
        )
    return pessoas


def assinatura(arquivo):
    antes = arquivo.stat()
    resumo = sha256()
    with arquivo.open("rb") as entrada:
        for parte in iter(lambda: entrada.read(1024 * 1024), b""):
            resumo.update(parte)
    depois = arquivo.stat()
    if (antes.st_mtime_ns, antes.st_size) != (depois.st_mtime_ns, depois.st_size):
        raise ValueError("A tabela mudou durante a leitura.")
    return resumo.hexdigest(), depois.st_mtime_ns


class FonteTabela:
    """Só troca a leitura em memória após validar e persistir a fonte escolhida."""

    def __init__(self, caminho_config):
        self.caminho_config = caminho_config
        self.arquivo = None
        self.pessoas = None
        self.ultima_leitura = None
        self.config = None
        self.versao = None

    def listar(self):
        return listar_tabelas(self.caminho_config.parent)

    def carregar(self, escolha=None):
        config = ler_config(self.caminho_config)
        anterior = config["arquivo"]
        if escolha is not None:
            if escolha not in self.listar():
                raise FileNotFoundError(escolha)
            config["arquivo"] = escolha
        arquivo = _arquivo_tabela(self.caminho_config, config)
        versao = assinatura(arquivo)
        pessoas = ler_tabela(self.caminho_config, config=config)
        if assinatura(arquivo) != versao:
            raise ValueError("A tabela mudou durante a leitura.")
        if config["arquivo"] != anterior:
            salvar_config(self.caminho_config, config)
        self.arquivo = config["arquivo"]
        self.config = config
        self.versao = versao
        self.pessoas = pessoas
        self.ultima_leitura = datetime.now()
