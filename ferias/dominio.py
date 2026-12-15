"""Registros, classificação diária e regras de férias."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import combinations


TOTAL = 30
UM_DIA = timedelta(days=1)
ALERTA_RESTANTE_NEGATIVO = "Foram marcados mais dias de férias e descontos do que os 30 dias disponíveis."


@dataclass(frozen=True)
class Bloco:
    numero: int
    dias: int | None
    inicio: date | None
    apresentacao: date | None


@dataclass(frozen=True)
class Parcela:
    matricula: str
    nome: str
    bloco: Bloco
    rotulo: str
    acumulado: int | None
    saldo_restante: int | None
    saldo_final: int | None
    dispensa: int | None
    dispensa_informada: str
    recompensa: int | None = None

    @property
    def termino(self):
        if self.bloco.apresentacao and self.bloco.apresentacao > date.min:
            return self.bloco.apresentacao - UM_DIA
        return None


@dataclass(frozen=True)
class Alerta:
    tipo: str
    mensagem: str
    parcelas: tuple[int, ...] = ()


@dataclass(frozen=True)
class Pessoa:
    linha: int
    matricula: str
    nome: str
    parcelas: tuple[Parcela, ...]
    problemas: tuple[Alerta, ...]
    saldo_final: int | None
    dispensa: int | None
    dispensa_informada: str
    recompensa: int | None = None
    unico: str = field(default="", repr=False)


    @property
    def alertas(self):
        return tuple(problema.mensagem for problema in self.problemas)


def texto(valor):
    return "" if valor is None else str(valor).strip()


def ler_data(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    entrada = texto(valor)
    for formato, padrao in (("%d/%m/%Y", r"\d{2}/\d{2}/\d{4}"),
                            ("%Y-%m-%d", r"\d{4}-\d{2}-\d{2}")):
        if re.fullmatch(padrao, entrada):
            try:
                return datetime.strptime(entrada, formato).date()
            except ValueError:
                return None
    return None


def ler_dias(valor, *, com_unidade=False):
    unidade = r"(?:\s*dias?)?" if com_unidade else ""
    encontrado = re.fullmatch(r"([+-]?\d+)(?:[.,]0+)?" + unidade,
                              texto(valor), re.IGNORECASE)
    return int(encontrado[1]) if encontrado else None


def ler_bloco(numero, valores, alertas):
    if not any(map(texto, valores)):
        return None
    prefixo = f"{numero}ª parcela"
    if not all(map(texto, valores)):
        alertas.append(Alerta("informações faltantes", f"Faltam informações na {prefixo}.", (numero,)))
    dias, inicio, apresentacao = valores
    quantidade = ler_dias(dias)
    if quantidade not in {10, 15, 30}:
        alertas.append(Alerta("dias inválidos", f"Informe 10, 15 ou 30 dias na {prefixo}.", (numero,)))
    elif quantidade == 15 and numero == 3:
        alertas.append(Alerta("ordem das parcelas", "Uma parcela de 15 dias só pode ser a 1ª ou a 2ª.", (numero,)))
    datas = []
    for campo, valor in (("início", inicio), ("apresentação", apresentacao)):
        data = ler_data(valor)
        if data is None:
            if not texto(valor):
                alertas.append(Alerta("data ausente", f"Falta a data de {campo} na {prefixo}.", (numero,)))
            else:
                alertas.append(Alerta("data inválida", f"A data de {campo} da {prefixo} é inválida.", (numero,)))
        datas.append(data)
    inicio, apresentacao = datas
    if inicio and apresentacao:
        if apresentacao <= inicio or (
            quantidade is not None and (apresentacao - inicio).days != quantidade
        ):
            alertas.append(Alerta(
                "apresentação divergente",
                f"As datas da {prefixo} não correspondem à quantidade de dias informada.", (numero,),
            ))
    return Bloco(numero, quantidade, inicio, apresentacao)


def somar_dias(blocos):
    dias = [bloco.dias for bloco in blocos]
    return None if None in dias else sum(dias)


def processar_pessoa(linha, matricula, nome, valores_blocos, valor_dispensa, *, valor_recompensa=None, unico=None):
    alertas = []
    blocos = tuple(
        bloco
        for numero, valores in enumerate(valores_blocos, 1)
        if (bloco := ler_bloco(numero, valores, alertas)) is not None
    )
    posicoes = {bloco.numero for bloco in blocos}
    if any(set(range(1, numero)) - posicoes for numero in posicoes):
        alertas.append(Alerta("ordem das parcelas", "Uma parcela foi preenchida antes de preencher a parcela anterior."))

    intervalos = [b for b in blocos if b.inicio and b.apresentacao and b.inicio < b.apresentacao]
    for primeiro, segundo in combinations(intervalos, 2):
        if max(primeiro.inicio, segundo.inicio) < min(primeiro.apresentacao, segundo.apresentacao):
            alertas.append(Alerta(
                "datas sobrepostas", f"{primeiro.numero}ª parcela e {segundo.numero}ª parcela com datas sobrepostas.",
                (primeiro.numero, segundo.numero),
            ))

    total = somar_dias(blocos)
    if sum(bloco.dias or 0 for bloco in blocos) > TOTAL:
        alertas.append(Alerta("total de dias", "A soma das parcelas passa de 30 dias."))
    unica = len(blocos) == 1 and blocos[0].dias == TOTAL
    if not unica and any(bloco.dias == TOTAL for bloco in blocos):
        alertas.append(Alerta("total de dias", "Uma parcela de 30 dias deve ser a única parcela preenchida."))

    dispensa_informada = texto(valor_dispensa)
    dispensa = ler_dias(valor_dispensa, com_unidade=True)
    if dispensa_informada and (dispensa is None or dispensa < 0):
        alertas.append(Alerta("descontos inválidos", "Informe os descontos como um número inteiro de dias, a partir de zero."))
        desconto = None
    else:
        desconto = dispensa or 0
    saldo_final = TOTAL - total - desconto if total is not None and desconto is not None else None
    recompensa = ler_dias(valor_recompensa, com_unidade=True)
    if saldo_final is not None and saldo_final < 0:
        alertas.append(Alerta("restante negativo", ALERTA_RESTANTE_NEGATIVO))

    parcelas = []
    matricula, nome = texto(matricula), texto(nome)
    for indice, bloco in enumerate(blocos):
        acumulado = somar_dias(blocos[:indice + 1])
        parcelas.append(Parcela(
            matricula, nome, bloco, "única" if unica else f"{bloco.numero}ª",
            acumulado, TOTAL - acumulado if acumulado is not None else None,
            saldo_final, desconto if dispensa_informada else None, dispensa_informada, recompensa,
        ))
    return Pessoa(linha, matricula, nome, tuple(parcelas), tuple(alertas),
                  saldo_final, desconto if dispensa_informada else None, dispensa_informada, recompensa, texto(unico))


def movimentos_no_periodo(pessoas, de, ate):
    entrando, apresentando = [], []
    for pessoa in pessoas:
        for parcela in pessoa.parcelas:
            inicio, apresentacao = parcela.bloco.inicio, parcela.bloco.apresentacao
            if inicio and de <= inicio <= ate:
                entrando.append(parcela)
            if apresentacao and de <= apresentacao <= ate:
                apresentando.append(parcela)
    return entrando, apresentando


def listas_do_dia(pessoas, dia):
    entrando, apresentando = movimentos_no_periodo(pessoas, dia, dia)
    em_ferias = []
    for pessoa in pessoas:
        for parcela in pessoa.parcelas:
            inicio, apresentacao = parcela.bloco.inicio, parcela.bloco.apresentacao
            if inicio and apresentacao and inicio <= dia < apresentacao:
                em_ferias.append(parcela)
    return entrando, apresentando, em_ferias


def situacao_ate(pessoas, dia):
    ainda_nao_tirou, terminou = [], []
    for pessoa in pessoas:
        blocos = [parcela.bloco for parcela in pessoa.parcelas]
        if not any(bloco.inicio and bloco.inicio <= dia for bloco in blocos):
            ainda_nao_tirou.append(pessoa)
        elif pessoa.saldo_final == 0 and all(
            bloco.inicio and bloco.apresentacao and bloco.inicio < bloco.apresentacao <= dia
            for bloco in blocos
        ):
            terminou.append(pessoa)
    return ainda_nao_tirou, terminou
