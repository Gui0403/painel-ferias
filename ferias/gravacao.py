"""Transações locais de edição e restauração, restritas à fonte lida."""

import json
import os
from contextlib import contextmanager
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile

from .edicao import Conflito, ErroEdicao, prever
from .infraestrutura import assinatura, ler_config, ler_tabela, salvar_config
from .planilhas import escrever, formulas, perfil


MUDOU = "A tabela ou a configuração mudou fora do painel. Recarregue antes de editar."
FALHA = ("Não foi possível gravar com segurança. Feche a tabela em outros programas, "
         "confira as permissões e o espaço disponível e tente novamente.")


def _registro(arquivo):
    chave = sha256(os.fsencode(arquivo.parent.resolve())).hexdigest()
    return Path.home() / ".painel-ferias" / chave / "ultima-edicao.json"


def pode_desfazer(fonte):
    if not fonte.arquivo:
        return False
    try:
        meta = ler_config(_registro(fonte.caminho_config.parent / fonte.arquivo))
        return meta["arquivo"] == fonte.arquivo and not meta["restauracao"]
    except (KeyError, OSError, ValueError):
        return False


@contextmanager
def _operacao():
    try:
        yield
    except ErroEdicao:
        raise
    except Exception as erro:
        # Não repassar à interface exceções de bibliotecas com valores da tabela.
        raise ErroEdicao(FALHA) from erro


def _conferir(fonte, versao):
    arquivo = fonte.caminho_config.parent / fonte.arquivo
    if arquivo.is_symlink():
        raise ErroEdicao("Escolha o arquivo original em vez de um link.")
    try:
        atual = assinatura(arquivo)
        config = dict(fonte.ler_config(), arquivo=fonte.arquivo)
    except (OSError, ValueError):
        raise Conflito(MUDOU) from None
    if atual != versao or atual != fonte.versao or config != fonte.config:
        raise Conflito(MUDOU)
    if any((arquivo.parent / nome).exists() for nome in (
            ".~lock." + arquivo.name + "#", "~$" + arquivo.name)):
        raise ErroEdicao("A tabela parece estar aberta em outro programa. Feche-a e tente novamente.")
    return arquivo


def abrir_edicao(fonte, pessoa):
    with _operacao():
        perfil(fonte.config)
        arquivo = _conferir(fonte, fonte.versao)
        bloqueios = formulas(arquivo, fonte.config, pessoa.linha)
        _conferir(fonte, fonte.versao)
        return fonte.versao, bloqueios


@contextmanager
def _temporario(arquivo):
    pasta = arquivo.parent / "backups-ferias"
    pasta.mkdir(mode=0o700, exist_ok=True)
    if pasta.is_symlink() or pasta.resolve().parent != arquivo.parent.resolve():
        raise ErroEdicao("A pasta de backups precisa estar ao lado da tabela.")
    trava = pasta / ".gravando"
    try:
        trava.touch(exist_ok=False)
    except FileExistsError:
        raise ErroEdicao("Já existe uma gravação em andamento. Confira a pasta de backups.") from None
    try:
        with NamedTemporaryFile(dir=arquivo.parent, prefix=".ferias-", suffix=arquivo.suffix,
                                delete=False) as saida:
            temp = Path(saida.name)
        try:
            yield temp, pasta
        finally:
            temp.unlink(missing_ok=True)
    finally:
        trava.unlink(missing_ok=True)


def _validar(fonte, temp, esperadas=None):
    antes = assinatura(temp)
    config = dict(fonte.config, arquivo=temp.name)
    obtidas = ler_tabela(fonte.caminho_config, config=config)
    if esperadas is not None and obtidas != esperadas:
        raise ErroEdicao("A releitura não confirmou as pessoas e parcelas esperadas. Nada foi substituído.")
    if antes != assinatura(temp):
        raise ErroEdicao("A cópia de validação foi alterada. Nada foi substituído.")
    return antes


def _substituir(fonte, arquivo, temp, pasta, versao, validada, linha, restaurando=False):
    _conferir(fonte, versao)
    agora = datetime.now().astimezone()
    backup = pasta / f"{arquivo.stem}-{agora:%Y%m%d-%H%M%S-%f}{arquivo.suffix}"
    with arquivo.open("rb") as entrada, backup.open("xb") as saida:
        copyfileobj(entrada, saida)
        saida.flush()
        os.fsync(saida.fileno())
    if assinatura(backup)[0] != versao[0]:
        raise Conflito(MUDOU)
    registro = _registro(arquivo)
    registro.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    anterior = ler_config(registro) if registro.exists() else None
    meta = dict(arquivo=arquivo.name, backup=backup.name, data=agora.isoformat(),
                linha=linha, antes=versao[0], depois=validada[0], restauracao=restaurando)
    # Preparar o histórico antes da troca. Uma falha de gravação de metadados
    # nunca deve deixar o original alterado sem possibilidade de desfazer.
    salvar_config(registro, meta)
    try:
        if assinatura(temp) != validada:
            raise ErroEdicao("O temporário mudou após a validação. Tente novamente.")
        _conferir(fonte, versao)
        os.replace(temp, arquivo)
    except Exception:
        if anterior is None:
            registro.unlink(missing_ok=True)
        else:
            salvar_config(registro, anterior)
        raise
    return backup.name


def salvar(fonte, pessoa, campos, versao, *, confirmado=False):
    with _operacao():
        arquivo = _conferir(fonte, versao)
        if not any(p is pessoa for p in fonte.pessoas):
            raise Conflito(MUDOU)
        atual = next((p for p in ler_tabela(fonte.caminho_config, config=fonte.config)
                      if p.linha == pessoa.linha), None)
        if atual is None or atual.unico != pessoa.unico or atual != pessoa:
            raise Conflito(MUDOU)
        previa = prever(pessoa, campos)
        if not previa.alterados:
            raise ErroEdicao("Nenhuma mudança para salvar.")
        if previa.avisos and not confirmado:
            raise ErroEdicao("Confirme os alertas antes de salvar.")
        with _temporario(arquivo) as (temp, pasta):
            escrever(arquivo, temp, fonte.config, pessoa, previa)
            # Uma linha ODS sem parcelas deixa de aparecer. Nos outros formatos
            # o leitor mantém linhas que ainda tenham identificação ou totais.
            nova = previa.pessoa
            manter = nova.parcelas or (arquivo.suffix.lower() != ".ods" and (
                nova.nome or nova.matricula or nova.unico or nova.dispensa_informada or nova.recompensa is not None))
            esperadas = [nova if p is pessoa else p for p in fonte.pessoas if p is not pessoa or manter]
            validada = _validar(fonte, temp, esperadas)
            return _substituir(fonte, arquivo, temp, pasta, versao, validada, pessoa.linha)


def desfazer(fonte):
    with _operacao():
        versao = fonte.versao
        arquivo = _conferir(fonte, versao)
        with _temporario(arquivo) as (temp, pasta):
            registro = _registro(arquivo)
            if not registro.exists():
                raise ErroEdicao("Ainda não há uma edição para desfazer.")
            meta = ler_config(registro)
            if meta["arquivo"] != arquivo.name or meta["restauracao"]:
                raise ErroEdicao("Não há uma última edição disponível para esta tabela.")
            if meta["depois"] != versao[0]:
                raise Conflito("A tabela mudou após a última edição. Restauração bloqueada.")
            nome = meta["backup"]
            copia = pasta / nome
            if Path(nome).name != nome or copia.is_symlink() or not copia.is_file():
                raise ErroEdicao("Backup indisponível. A tabela foi mantida.")
            with copia.open("rb") as entrada, temp.open("wb") as saida:
                copyfileobj(entrada, saida)
            if assinatura(temp)[0] != meta["antes"]:
                raise ErroEdicao("O backup foi alterado. Restauração bloqueada.")
            validada = _validar(fonte, temp)
            return _substituir(fonte, arquivo, temp, pasta, versao, validada, meta["linha"], True)
