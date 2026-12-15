"""Leitura dos valores persistidos em uma planilha OpenDocument."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from xml.etree import ElementTree
from zipfile import ZipFile


OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


class AbaAusente(ValueError):
    """A tabela não tem a aba indicada nas configurações."""


@dataclass(frozen=True)
class ValorCalculado:
    valor: object
    formula: str = ""


def _texto(elemento):
    partes = [elemento.text or ""]
    for filho in elemento:
        if filho.tag == TEXT + "s":
            partes.append(" " * int(filho.get(TEXT + "c", 1)))
        elif filho.tag == TEXT + "tab":
            partes.append("\t")
        elif filho.tag == TEXT + "line-break":
            partes.append("\n")
        else:
            partes.append(_texto(filho))
        partes.append(filho.tail or "")
    return "".join(partes)


def _valor(celula):
    atributos = celula.attrib
    tipo = atributos.get(OFFICE + "value-type")
    if tipo == "date":
        valor = atributos.get(OFFICE + "date-value")
        if valor:
            try:
                return datetime.fromisoformat(valor).date()
            except ValueError:
                return valor
        return None
    if tipo in {"float", "percentage", "currency"}:
        valor = atributos.get(OFFICE + "value")
        if valor is not None:
            try:
                numero = Decimal(valor)
                if numero.is_finite() and abs(numero) <= 10**9 and numero == numero.to_integral_value():
                    return int(numero)
            except InvalidOperation:
                pass
        return valor
    if tipo == "boolean":
        return atributos.get(OFFICE + "boolean-value")
    if OFFICE + "string-value" in atributos:
        return atributos[OFFICE + "string-value"]
    if tipo in (None, "void") and TABLE + "formula" in atributos:
        return None
    return "\n".join(_texto(p) for p in celula.findall(TEXT + "p")) or None


def _linhas(aba):
    for elemento in aba:
        if elemento.tag == TABLE + "table-row":
            yield elemento
        elif elemento.tag in {TABLE + "table-header-rows", TABLE + "table-row-group", TABLE + "table-rows"}:
            yield from _linhas(elemento)


def linhas_ods(arquivo, nome_aba, limite):
    with ZipFile(arquivo, "r") as pacote, pacote.open("content.xml", "r") as xml:
        raiz = ElementTree.parse(xml).getroot()
    planilha = raiz.find(f"{OFFICE}body/{OFFICE}spreadsheet")
    if planilha is None:
        raise ValueError("O arquivo não contém uma planilha OpenDocument.")
    aba = next((a for a in planilha.findall(TABLE + "table") if a.get(TABLE + "name") == nome_aba), None)
    if aba is None:
        raise AbaAusente(f"Aba {nome_aba!r} não encontrada.")

    numero = 1
    for linha in _linhas(aba):
        repeticoes = int(linha.get(TABLE + "number-rows-repeated", 1))
        valores = []
        ultima_coluna = 0
        for celula in linha:
            if celula.tag not in {TABLE + "table-cell", TABLE + "covered-table-cell"}:
                continue
            tamanho = min(int(celula.get(TABLE + "number-columns-repeated", 1)), limite - len(valores))
            valor = _valor(celula) if celula.tag == TABLE + "table-cell" else None
            if TABLE + "formula" in celula.attrib:
                valor = ValorCalculado(valor, celula.get(TABLE + "formula"))
            valores.extend([valor] * tamanho)
            if valor is not None:
                ultima_coluna = len(valores)
            if len(valores) == limite:
                break
        yield numero, repeticoes, valores[:ultima_coluna]
        numero += repeticoes
