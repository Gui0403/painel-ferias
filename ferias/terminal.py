"""Conferência diária no terminal."""

import argparse
import csv
import sys
from datetime import date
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
            if parcela.dispensa_informada:
                valor = (f"{parcela.dispensa} dias" if parcela.dispensa is not None
                         else parcela.dispensa_informada)
                dispensa = f" | dispensa: {valor}"
            print(
                f"- {parcela.matricula} | {parcela.nome} | parcela {parcela.rotulo} "
                f"| dias: {exibir_numero(bloco.dias)} | início: {exibir_data(bloco.inicio)} "
                f"| término: {exibir_data(parcela.termino)} | apresentação: {exibir_data(bloco.apresentacao)} "
                f"| acumulados: {exibir_numero(parcela.acumulado)}/30 "
                f"| saldo após parcela: {exibir_numero(parcela.saldo_restante)} "
                f"| saldo final: {exibir_numero(parcela.saldo_final)}{dispensa}"
            )
    com_alerta = [pessoa for pessoa in pessoas if pessoa.alertas]
    print(f"\nLinhas com alertas ({len(com_alerta)})")
    for pessoa in com_alerta:
        print(f"- Linha {pessoa.linha}: {pessoa.matricula} | {pessoa.nome} | " + " ".join(pessoa.alertas))


def main():
    parser = argparse.ArgumentParser(description="Confere as férias de uma data na tabela configurada.")
    parser.add_argument("--data", help="Data no formato dd/mm/aaaa ou aaaa-mm-dd. Padrão: hoje.")
    args = parser.parse_args()
    dia = ler_data(args.data) if args.data is not None else date.today()
    if dia is None:
        parser.error("data inválida. Use dd/mm/aaaa ou aaaa-mm-dd.")
    try:
        pessoas = ler_tabela()
    except (OSError, ValueError, TypeError, KeyError, LookupError, csv.Error, BadZipFile) as erro:
        print(f"Erro ao ler a tabela: {erro}", file=sys.stderr)
        return 1
    conferir(pessoas, dia)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
