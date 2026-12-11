"""Busca, intervalos e textos da interface de férias."""

import unicodedata
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from .dominio import movimentos_no_periodo, situacao_ate


PERIODOS = ("Hoje", "Nesta semana", "Neste mês")
MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
    "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)


@dataclass
class DadosPainel:
    intervalo: str
    movimentos: tuple
    situacao: tuple
    alertas: list


def exibir_numero(valor):
    return "indisponível" if valor is None else str(valor)


def exibir_data(valor):
    return valor.strftime("%d/%m/%Y") if valor else "indisponível"


def normalizar(valor):
    return "".join(
        letra for letra in unicodedata.normalize("NFD", valor.casefold())
        if not unicodedata.combining(letra)
    )


def filtrar_pessoas(pessoas, busca):
    termo = normalizar(busca.strip())
    return [p for p in pessoas if termo in normalizar(p.nome)]


def intervalo_do_periodo(dia, periodo):
    if periodo == PERIODOS[1]:
        inicio = dia - timedelta(days=dia.weekday())
        fim = date.fromordinal(min(date.max.toordinal(), inicio.toordinal() + 6))
        return inicio, fim, f"Semana de {exibir_data(inicio)} a {exibir_data(fim)}"
    if periodo == PERIODOS[2]:
        inicio = dia.replace(day=1)
        fim = dia.replace(day=monthrange(dia.year, dia.month)[1])
        return inicio, fim, f"{MESES[dia.month - 1]} de {dia.year}"
    return dia, dia, exibir_data(dia)


def quantidade_de_dias(valor):
    if valor is None:
        return "indisponível"
    return f"{valor} {'dia' if abs(valor) == 1 else 'dias'}"


def resumo_saldo(item):
    restante = f"Restante: {quantidade_de_dias(item.saldo_final)}"
    if item.dispensa_informada:
        return f"Descontos: {quantidade_de_dias(item.dispensa)} · {restante}"
    return restante


def detalhes_parcela(parcela):
    bloco = parcela.bloco
    dias = " com dias não informados" if bloco.dias is None else f" de {quantidade_de_dias(bloco.dias)}"
    titulo = f"{parcela.nome} — Parcela {parcela.rotulo}{dias}"
    datas = (f"{exibir_data(bloco.inicio)} a {exibir_data(parcela.termino)}"
             f" · Apresentação {exibir_data(bloco.apresentacao)}")
    return titulo, datas, resumo_saldo(parcela)


def preparar_painel(pessoas, dia, busca="", periodo=PERIODOS[0]):
    inicio, fim, descricao = intervalo_do_periodo(dia, periodo)
    filtradas = filtrar_pessoas(pessoas, busca)
    movimentos = tuple(
        [detalhes_parcela(p) for p in grupo]
        for grupo in movimentos_no_periodo(filtradas, inicio, fim)
    )
    situacao = tuple(
        [(p.nome, resumo_saldo(p)) for p in grupo] for grupo in situacao_ate(filtradas, dia)
    )
    alertas = [(p.nome or f"Linha {p.linha}", *p.alertas) for p in pessoas if p.alertas]
    return DadosPainel(descricao, movimentos, situacao, alertas)

