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
from .pasta import FORMATOS, Preferencias, listar_tabelas, tabela_padrao


def _blocos(*trios):
    return [{"dias": d, "inicio": i, "apresentacao": a} for d, i, a in trios]


# Mapeamento embutido, igual ao config.example.json. Um config.json na pasta, se existir, prevalece.
CONFIG_PADRAO = {
    "aba": "Férias",
    "primeira_linha_dados": 2,
    "colunas": {
        "matricula": "A",
        "nome": "B",
        "blocos": _blocos(("C", "D", "E"), ("F", "G", "H"), ("I", "J", "K")),
        "dispensa": "L",
    },
    "por_formato": {
        ".ods": {
            "aba": "dados",
            "primeira_linha_dados": 5,
            "colunas": {
                "p_grad": "A",
                "nome": "B",
                "unico": "C",
                "blocos": _blocos(("D", "E", "F"), ("G", "H", "I"), ("J", "K", "L")),
                "dispensa": "AL",
                "recompensa": "BL",
            },
        },
    },
}


class ColunasInvalidas(ValueError):
    """As colunas configuradas não correspondem à tabela."""


class PastaSemPlanilhas(FileNotFoundError):
    """Nenhuma planilha compatível na pasta de trabalho."""

    def __init__(self, pasta):
        super().__init__(
            f"Nenhuma planilha .ods, .xlsx, .xlsm ou .csv em {pasta}. "
            "Coloque o executável na mesma pasta das planilhas .ods de cada ano."
        )
        self.pasta = pasta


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
            f"Tabela {nome!r} não encontrada na pasta. "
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
    """Só troca a leitura em memória após validar a fonte escolhida.

    A pasta de trabalho é a pasta de `caminho_config`. O config.json é opcional: sem ele,
    vale o mapeamento embutido. A última escolha fica nas preferências do usuário.
    """

    def __init__(self, caminho_config, preferencias=None):
        self.caminho_config = Path(caminho_config)
        self.preferencias = Preferencias() if preferencias is None else preferencias
        self.arquivo = None
        self.pessoas = None
        self.ultima_leitura = None
        self.config = None
        self.versao = None

    @property
    def pasta(self):
        return self.caminho_config.parent

    def ler_config(self):
        if self.caminho_config.is_file():
            return ler_config(self.caminho_config)
        return json.loads(json.dumps(CONFIG_PADRAO))

    def listar(self):
        return listar_tabelas(self.pasta)

    def escolha_inicial(self, config, nomes):
        if self.arquivo in nomes:
            return self.arquivo
        if isinstance(config.get("arquivo"), str) and self.caminho_config.is_file():
            # Com config.json (modo antigo), ele decide; um nome ausente gera erro com a lista da pasta.
            return config["arquivo"]
        lembrada = self.preferencias.tabela(self.pasta)
        return lembrada if lembrada in nomes else tabela_padrao(nomes)

    def carregar(self, escolha=None):
        config = self.ler_config()
        nomes = self.listar()
        if escolha is not None:
            if escolha not in nomes:
                raise FileNotFoundError(escolha)
        elif self.arquivo is not None:
            escolha = self.arquivo
        else:
            escolha = self.escolha_inicial(config, nomes)
            if escolha is None:
                raise PastaSemPlanilhas(self.pasta)
        config["arquivo"] = escolha
        arquivo = _arquivo_tabela(self.caminho_config, config)
        versao = assinatura(arquivo)
        pessoas = ler_tabela(self.caminho_config, config=config)
        if assinatura(arquivo) != versao:
            raise ValueError("A tabela mudou durante a leitura.")
        self.preferencias.lembrar_tabela(self.pasta, escolha)
        if self.caminho_config.is_file() and ler_config(self.caminho_config).get("arquivo") != escolha:
            # Compatibilidade: quem usa config.json continua vendo a escolha gravada nele.
            salvar_config(self.caminho_config, config)
        self.arquivo = config["arquivo"]
        self.config = config
        self.versao = versao
        self.pessoas = pessoas
        self.ultima_leitura = datetime.now()
