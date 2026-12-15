"""Prévia das parcelas. Nenhum acesso à planilha nesta etapa."""

import re
from dataclasses import dataclass
from datetime import timedelta

from .apresentacao import preparar_alertas
from .dominio import Pessoa, ler_data, processar_pessoa


class ErroEdicao(ValueError):
    """Mensagem segura para a interface."""


class Conflito(ErroEdicao):
    """A fonte não corresponde mais à leitura exibida."""


@dataclass(frozen=True)
class Previa:
    pessoa: Pessoa
    alterados: tuple[int, ...]
    avisos: tuple[str, ...]


def blocos(pessoa):
    valores = [(None, None, None)] * 3
    for parcela in pessoa.parcelas:
        b = parcela.bloco
        valores[b.numero - 1] = (b.dias, b.inicio, b.apresentacao)
    return valores


def calcular(numero, dias, inicio):
    dias = "" if dias is None else str(dias).strip()
    inicio = "" if inicio is None else str(inicio).strip()
    if not dias and not inicio:
        return None, None, None
    if not inicio:
        raise ErroEdicao(f"Informe a data de início da {numero}ª parcela.")
    if not dias:
        raise ErroEdicao(f"{numero}ª parcela: preencha dias e início ou limpe a parcela.")
    if not re.fullmatch(r"[0-9]{1,7}", dias) or int(dias) <= 0:
        raise ErroEdicao(f"{numero}ª parcela: informe dias inteiros maiores que zero.")
    data = ler_data(inicio)
    if not data:
        raise ErroEdicao(f"{numero}ª parcela: data inválida. Use dd/mm/aaaa.")
    try:
        return int(dias), data, data + timedelta(days=int(dias))
    except OverflowError:
        raise ErroEdicao(f"{numero}ª parcela: apresentação fora do calendário.") from None


def pessoa_com_parcelas(original, novos):
    return processar_pessoa(original.linha, original.matricula, original.nome, novos,
                            original.dispensa_informada, valor_recompensa=original.recompensa,
                            unico=original.unico)


def aviso_limpeza(numero):
    return f"A {numero}ª parcela será limpa ao salvar."


def prever(original, campos):
    if len(campos) != 3:
        raise ErroEdicao("Confira os três blocos de férias.")
    novos = [calcular(i, *par) for i, par in enumerate(campos, 1)]
    pessoa = pessoa_com_parcelas(original, novos)
    for problema in pessoa.problemas:
        if problema.tipo == "datas sobrepostas":
            raise ErroEdicao(problema.mensagem)
    for anterior, atual in zip(pessoa.parcelas, pessoa.parcelas[1:]):
        if anterior.bloco.inicio > atual.bloco.inicio:
            raise ErroEdicao(f"A {atual.bloco.numero}ª parcela começa antes da "
                             f"{anterior.bloco.numero}ª. Confira a ordem das datas.")

    avisos = [texto for _, texto, *_ in preparar_alertas([pessoa], "")]
    anteriores = {p.bloco.numero: p.bloco for p in original.parcelas}
    alterados = []
    for numero, (dias, inicio, fim) in enumerate(novos, 1):
        antigo = anteriores.get(numero)
        if antigo is None:
            if dias is not None:
                alterados.append(numero)
        elif (antigo.dias, antigo.inicio, antigo.apresentacao) != (dias, inicio, fim) or dias is None:
            alterados.append(numero)
            if dias is None:
                avisos.append(aviso_limpeza(numero))
            elif (antigo.dias, antigo.inicio) == (dias, inicio):
                avisos.append(f"A apresentação da {numero}ª parcela será ajustada para {fim:%d/%m/%Y}.")
    return Previa(pessoa, tuple(alterados), tuple(avisos))
