"""Busca, intervalos e textos da interface de férias."""

import unicodedata
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from .dominio import movimentos_no_periodo, situacao_ate


PERIODOS = ("Hoje", "Nesta semana", "Neste mês")
PESSOA_SEM_NOME = "Pessoa sem nome na tabela"
PREFIXO_RESTANTE_NEGATIVO = "Restante negativo:"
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
    linhas: tuple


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
    campos = []
    if item.dispensa is not None and item.dispensa > 0:
        campos.append(f"Descontos: {quantidade_de_dias(item.dispensa)}")
    campos.append(f"Restante: {quantidade_de_dias(item.saldo_final)}")
    if item.recompensa is not None and item.recompensa > 0:
        campos.append(f"Recompensa: {quantidade_de_dias(item.recompensa)}")
    return " · ".join(campos)


def detalhes_parcela(parcela):
    bloco = parcela.bloco
    dias = " com dias não informados" if bloco.dias is None else f" de {quantidade_de_dias(bloco.dias)}"
    titulo = f"{parcela.nome} — Parcela {parcela.rotulo}{dias}"
    datas = (f"{exibir_data(bloco.inicio)} a {exibir_data(parcela.termino)}"
             f" · Apresentação {exibir_data(bloco.apresentacao)}")
    return titulo, datas, resumo_saldo(parcela)


def detalhe_alerta(pessoa, problema, parcelas, nome_repetido):
    if problema.tipo == "apresentação divergente":
        bloco, = parcelas
        if bloco.dias is not None:
            esperado = bloco.inicio.toordinal() + bloco.dias
            if 1 <= esperado <= date.max.toordinal():
                return (f"{bloco.numero}ª parcela com apresentação divergente: início em "
                        f"{exibir_data(bloco.inicio)}, {quantidade_de_dias(bloco.dias)}, "
                        f"apresentação registrada em {exibir_data(bloco.apresentacao)}; "
                        f"o esperado seria {exibir_data(date.fromordinal(esperado))}.")

    detalhe = problema.mensagem
    if problema.tipo == "restante negativo":
        detalhe = (f"{PREFIXO_RESTANTE_NEGATIVO} {quantidade_de_dias(pessoa.saldo_final)}. "
                   "Confira parcelas e descontos.")
    if nome_repetido and parcelas:
        datas = " · ".join(f"{b.numero}ª parcela: início {exibir_data(b.inicio)}, "
                          f"apresentação {exibir_data(b.apresentacao)}" for b in parcelas)
        detalhe = f"{detalhe} {datas}."
    return detalhe


def _alertas_com_linha(pessoas, busca):
    termo = normalizar(busca.strip())
    nomes = Counter(normalizar(p.nome) for p in pessoas if p.nome)
    alertas = []
    for pessoa in pessoas:
        nome = pessoa.nome or PESSOA_SEM_NOME
        chave = normalizar(nome)
        if termo not in chave:
            continue
        blocos = tuple(p.bloco for p in pessoa.parcelas)
        for problema in pessoa.problemas:
            parcelas = tuple(b for b in blocos if not problema.parcelas or b.numero in problema.parcelas)
            texto = detalhe_alerta(pessoa, problema, parcelas, nomes[chave] > 1)
            referencia = () if pessoa.nome else (f"Linha {pessoa.linha} na tabela.",)
            alertas.append((chave, normalizar(problema.tipo), (nome, texto, *referencia), pessoa.linha))
    return [(card, linha) for _, _, card, linha in sorted(alertas)]


def preparar_alertas(pessoas, busca):
    return [card for card, _ in _alertas_com_linha(pessoas, busca)]


def preparar_painel(pessoas, dia, busca="", periodo=PERIODOS[0]):
    inicio, fim, descricao = intervalo_do_periodo(dia, periodo)
    filtradas = filtrar_pessoas(pessoas, busca)
    eventos = movimentos_no_periodo(filtradas, inicio, fim)
    ano = situacao_ate(filtradas, dia)
    movimentos = tuple([detalhes_parcela(p) for p in grupo] for grupo in eventos)
    situacao = tuple([(p.nome, resumo_saldo(p)) for p in grupo] for grupo in ano)
    alertas = _alertas_com_linha(pessoas, busca)
    # A ligação é pela linha de origem, inclusive para homônimos com datas iguais.
    origem = {id(parcela): p.linha for p in filtradas for parcela in p.parcelas}
    linhas = tuple([origem[id(p)] for p in grupo] for grupo in eventos)
    linhas += tuple([p.linha for p in grupo] for grupo in ano)
    linhas += ([linha for _, linha in alertas],)
    return DadosPainel(descricao, movimentos, situacao, [card for card, _ in alertas], linhas)

