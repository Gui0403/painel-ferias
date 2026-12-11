"""Conferência diária no terminal."""

import argparse
import csv
import sys
from collections import Counter
from datetime import date
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from .dominio import ler_data, listas_do_dia
from .infraestrutura import ler_tabela
from .apresentacao import exibir_data, exibir_numero


def conferir(pessoas, dia):
    print(f"Conferência de férias — {exibir_data(dia)}")
    titulos = ("Entrando de férias", "Apresentando-se de férias", "Em férias no dia")
    for titulo, parcelas in zip(titulos, listas_do_dia(pessoas, dia)):
        print(f"\n{titulo} ({len(parcelas)})")
        for parcela in parcelas:
            bloco = parcela.bloco
            dispensa = ""
            if parcela.dispensa is not None and parcela.dispensa > 0:
                dispensa = f" | dispensa: {parcela.dispensa} dias"
            recompensa = ""
            if parcela.recompensa is not None and parcela.recompensa > 0:
                recompensa = f" | recompensa: {parcela.recompensa} dias"
            print(
                f"- {parcela.matricula} | {parcela.nome} | parcela {parcela.rotulo} "
                f"| dias: {exibir_numero(bloco.dias)} | início: {exibir_data(bloco.inicio)} "
                f"| término: {exibir_data(parcela.termino)} | apresentação: {exibir_data(bloco.apresentacao)} "
                f"| acumulados: {exibir_numero(parcela.acumulado)}/30 "
                f"| saldo após parcela: {exibir_numero(parcela.saldo_restante)} "
                f"| saldo final: {exibir_numero(parcela.saldo_final)}{dispensa}{recompensa}"
            )
    alertas = Counter(problema.tipo for pessoa in pessoas for problema in pessoa.problemas)
    print(f"\nAlertas ({sum(alertas.values())})")
    for tipo, quantidade in sorted(alertas.items()):
        print(f"- {tipo}: {quantidade}")


def main():
    parser = argparse.ArgumentParser(description="Confere as férias de uma data na tabela configurada.")
    parser.add_argument("--data", help="Data no formato dd/mm/aaaa ou aaaa-mm-dd. Padrão: hoje.")
    args = parser.parse_args()
    dia = ler_data(args.data) if args.data is not None else date.today()
    if dia is None:
        parser.error("data inválida. Use dd/mm/aaaa ou aaaa-mm-dd.")
    try:
        pessoas = ler_tabela()
    except (OSError, ValueError, TypeError, KeyError, LookupError, csv.Error, BadZipFile, ParseError) as erro:
        print(f"Erro ao ler a tabela: {erro}", file=sys.stderr)
        return 1
    conferir(pessoas, dia)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
