"""Planilhas .ods de férias 100% fictícias, uma por ano, para testes e validação do executável.

Uso: python -m tests.ficticio PASTA   (cria Ferias 2024.ods, Ferias 2025.ods e Ferias 2026.ods)
"""

import sys
from datetime import date, timedelta
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_STORED, ZipFile

from ferias.ods import OFFICE, TABLE, TEXT

# Quantas pessoas cada ano tem, e quantas delas já têm parcelas. Os números variam por ano
# para que a troca de planilha seja visível na contagem.
ANOS = {2024: (4, 3), 2025: (6, 5), 2026: (8, 6)}
NOMES = ("Ana Fictícia", "Bruno Inventado", "Carla Exemplo", "Davi Modelo", "Eva Teste",
         "Fábio Amostra", "Gina Ensaio", "Hugo Demonstração")


def _celula(linha, valor=None, *, repeticoes=1):
    elemento = SubElement(linha, TABLE + "table-cell")
    if repeticoes != 1:
        elemento.set(TABLE + "number-columns-repeated", str(repeticoes))
    if isinstance(valor, date):
        elemento.set(OFFICE + "value-type", "date")
        elemento.set(OFFICE + "date-value", valor.isoformat())
    elif isinstance(valor, int):
        elemento.set(OFFICE + "value-type", "float")
        elemento.set(OFFICE + "value", str(valor))
    elif isinstance(valor, str):
        elemento.set(OFFICE + "value-type", "string")
        SubElement(elemento, TEXT + "p").text = valor


def _pessoa(aba, nome, parcelas):
    linha = SubElement(aba, TABLE + "table-row")
    _celula(linha, "Grupo fictício")
    _celula(linha, nome)
    _celula(linha, nome.split()[0].upper())
    for dias, inicio in parcelas:
        _celula(linha, dias)
        _celula(linha, inicio)
        _celula(linha, inicio + timedelta(days=dias))
    _celula(linha, repeticoes=9 - 3 * len(parcelas) + 25)
    _celula(linha, 0)
    _celula(linha, repeticoes=25)
    _celula(linha, 0)


def pessoas_do_ano(ano):
    total, com_parcela = ANOS[ano]
    for indice, nome in enumerate(NOMES[:total]):
        inicio = date(ano, 1 + indice, 5)
        yield nome, ([(30, inicio)] if indice < com_parcela else [])


MANIFESTO = """<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">
 <manifest:file-entry manifest:full-path="/" manifest:version="1.2" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>
 <manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/>
 <manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>
</manifest:manifest>
"""
ESTILOS = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-styles xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" office:version="1.2"/>
"""


def criar_ods_ano(caminho, ano):
    documento = Element(OFFICE + "document-content", {OFFICE + "version": "1.2"})
    corpo = SubElement(documento, OFFICE + "body")
    planilhas = SubElement(corpo, OFFICE + "spreadsheet")
    dados = SubElement(planilhas, TABLE + "table", {TABLE + "name": "dados"})
    for titulo in (f"Férias {ano} (dados fictícios)", "", "", "Cabeçalho"):
        _celula(SubElement(dados, TABLE + "table-row"), titulo)
    for nome, parcelas in pessoas_do_ano(ano):
        _pessoa(dados, nome, parcelas)
    with ZipFile(caminho, "w") as pacote:
        pacote.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet", ZIP_STORED)
        pacote.writestr("content.xml", tostring(documento, encoding="utf-8", xml_declaration=True))
        pacote.writestr("styles.xml", ESTILOS)
        pacote.writestr("META-INF/manifest.xml", MANIFESTO)


def criar_pasta(pasta):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    criados = []
    for ano in ANOS:
        destino = pasta / f"Ferias {ano}.ods"
        criar_ods_ano(destino, ano)
        criados.append(destino)
    return criados


if __name__ == "__main__":
    for arquivo in criar_pasta(sys.argv[1]):
        print(arquivo)
