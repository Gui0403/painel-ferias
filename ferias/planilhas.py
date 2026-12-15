"""Escrita limitada aos blocos mapeados, sempre em um destino temporário."""

import csv
import io
import re
from datetime import date
from xml.dom import minidom
from xml.parsers import expat
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.styles.numbers import is_date_format
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.utils.datetime import to_excel

from .edicao import ErroEdicao, blocos
from .infraestrutura import indice_coluna
from .ods import OFFICE, TABLE, TEXT, ValorCalculado, linhas_ods


T, O, P = (ns[1:-1] for ns in (TABLE, OFFICE, TEXT))
CALC = "urn:org:documentfoundation:names:experimental:calc:xmlns:calcext:1.0"
X = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
CSV_LEITURA = "CSV somente leitura: é necessário um registro por linha e exatamente as colunas configuradas."


def perfil(config):
    extensao = "." + config["arquivo"].rsplit(".", 1)[-1].lower()
    if extensao not in (".ods", ".xlsx", ".csv"):
        raise ErroEdicao("Este formato é somente leitura. A edição não preserva macros.")
    cfg = {**config, **config.get("por_formato", {}).get(extensao, {})}
    col = cfg["colunas"]
    pos = [indice_coluna(b[k]) + 1 for b in col["blocos"] for k in ("dias", "inicio", "apresentacao")]
    modelo = (pos == list(range(3, 12)) and indice_coluna(col["dispensa"]) == 11
              and indice_coluna(col["matricula"]) == 0 and extensao != ".ods")
    dados = (pos == list(range(4, 13)) and indice_coluna(col["dispensa"]) == 37
             and indice_coluna(col["recompensa"]) == 63 and indice_coluna(col["unico"]) == 2
             and indice_coluna(col["p_grad"]) == 0
             and cfg.get("aba") == "dados" and cfg.get("primeira_linha_dados") == 5)
    if not (modelo or dados) or indice_coluna(col["nome"]) != 1 or cfg.get("aba", "").strip().casefold() in (
            "relatorio", "relatório"):
        raise ErroEdicao("Mapeamento somente leitura. Confira a aba e as posições das parcelas.")
    return cfg, pos[0]


def _filhos(no, ns, *nomes):
    return [f for f in no.childNodes if f.namespaceURI == ns and f.localName in nomes]


def _xml(original, editar):
    # O DOM localiza os nós por namespace. Só serializamos os trechos alterados,
    # preservando prefixos de fórmulas e os bytes de todas as demais regiões.
    if b"<!DOCTYPE" in original or b"\x00" in original:
        raise ErroEdicao("XML com declaração ou codificação não suportada para edição.")
    with minidom.parseString(original) as doc:
        elementos = iter(doc.getElementsByTagName("*"))
        limites = {}
        pilha = []
        parser = expat.ParserCreate()

        def abrir(nome, attrs):
            no = next(elementos)
            pilha.append((no, parser.CurrentByteIndex))

        def fechar(nome):
            no, inicio = pilha.pop()
            fim = parser.CurrentByteIndex
            if original[fim - 2:fim] != b"/>" or original.find(b"<", inicio + 1, fim) != -1:
                fim = original.index(b">", fim) + 1
            limites[no] = inicio, fim

        parser.StartElementHandler, parser.EndElementHandler = abrir, fechar
        parser.Parse(original, True)
        trocas = editar(doc)
        for no, novos in sorted(trocas.items(), key=lambda item: limites[item[0]], reverse=True):
            inicio, fim = limites[no]
            original = original[:inicio] + b"".join(n.toxml(encoding="utf-8") for n in novos) + original[fim:]
        return original


def _pacote(origem, destino, entrada, editar):
    with ZipFile(origem) as leitura, ZipFile(destino, "w") as saida:
        nomes = leitura.namelist()
        if len(nomes) != len(set(nomes)) or any("signature" in n.lower() for n in nomes):
            raise ErroEdicao("Pacote assinado ou com arquivos duplicados. Edição bloqueada.")
        saida.comment = leitura.comment
        for info in leitura.infolist():
            conteudo = leitura.read(info)
            if info.filename == entrada:
                conteudo = _xml(conteudo, editar)
            saida.writestr(info, conteudo)


def _soma_simples(formula, coluna, linha, ods):
    """Só aceita referências às duas células da própria parcela e linha."""
    dias = f"{get_column_letter(coluna - 2)}{linha}"
    inicio = f"{get_column_letter(coluna - 1)}{linha}"
    expr = formula.upper().strip()
    if ods:
        if not expr.startswith(("OF:=", "OOOC:=")):
            return False
        expr = expr.split("=", 1)[1]
        expr = re.sub(r"\[\.([^\[\]]+?)\]", r"\1", expr).replace(":.", ":")
    else:
        expr = expr.removeprefix("=")
    expr = re.sub(r"\$?([A-Z]+)\$?(\d+)", r"\1\2", expr)
    expr = re.sub(r"\s*([+:,;()])\s*", r"\1", expr)
    return expr in {f"SUM({dias}:{inicio})", f"{dias}+{inicio}", f"{inicio}+{dias}",
                    f"SUM({dias},{inicio})", f"SUM({inicio},{dias})",
                    f"SUM({dias};{inicio})", f"SUM({inicio};{dias})"}


def _formula(coluna, linha):
    raise ErroEdicao(f"{get_column_letter(coluna)}{linha} contém fórmula. "
                     "Só é permitida a soma de início e dias na apresentação.")


def formulas(arquivo, config, linha):
    cfg, primeira = perfil(config)
    if arquivo.suffix.lower() == ".ods":
        for numero, repeticoes, valores in linhas_ods(arquivo, cfg["aba"], 12):
            if numero <= linha < numero + repeticoes:
                restricoes = {}
                for i, v in enumerate(valores, 1):
                    if i < primeira or not isinstance(v, ValorCalculado):
                        continue
                    if (i - primeira) % 3 != 2:
                        _formula(i, linha)
                    if not _soma_simples(v.formula, i, linha, True):
                        restricoes[(i - primeira) // 3 + 1] = f"{get_column_letter(i)}{linha}"
                return restricoes
    elif arquivo.suffix.lower() == ".xlsx":
        livro = load_workbook(arquivo, read_only=True, data_only=False)
        try:
            for c in livro[cfg["aba"]][linha][:12]:
                if c.data_type == "f" and c.column >= primeira and not (
                        (c.column - primeira) % 3 == 2 and isinstance(c.value, str)
                        and _soma_simples(c.value, c.column, linha, False)):
                    _formula(c.column, linha)
        finally:
            livro.close()
    elif arquivo.suffix.lower() == ".csv":
        _csv(arquivo, None, cfg, linha, {}, primeira)
    return {}


def _repetido(no, atributo, quantidade):
    if quantidade > 1:
        no.setAttributeNS(T, no.getAttributeNodeNS(T, atributo).name, str(quantidade))
    elif no.hasAttributeNS(T, atributo):
        no.removeAttributeNS(T, atributo)


def _prefixo(no, ns):
    while no and no.nodeType == no.ELEMENT_NODE:
        for atributo in no.attributes.values():
            if atributo.prefix == "xmlns" and atributo.value == ns:
                return atributo.localName + ":"
        no = no.parentNode
    raise ErroEdicao("Não foi possível preservar os espaços de nomes do ODS.")


def _valor_ods(original, valor):
    if original.localName != "table-cell" or any("spanned" in a.localName for a in original.attributes.values()):
        raise ErroEdicao("A parcela contém células mescladas ou matriciais.")
    no = original.cloneNode(True)
    for filho in list(no.childNodes):
        if filho.nodeType == no.ELEMENT_NODE:
            if filho.namespaceURI != P or filho.localName != "p" or any(
                    c.nodeType == no.ELEMENT_NODE for c in filho.childNodes):
                raise ErroEdicao("Célula com objeto, comentário ou texto formatado. Edição bloqueada.")
            no.removeChild(filho)
    for atributo in list(no.attributes.values()):
        if atributo.namespaceURI in (O, CALC) and ("value" in atributo.localName or atributo.localName == "currency"):
            no.removeAttributeNode(atributo)
    if valor is not None:
        data = isinstance(valor, date)
        tipo = "date" if data else "float"
        prefixo = _prefixo(original, O)
        no.setAttributeNS(O, prefixo + "value-type", tipo)
        no.setAttributeNS(O, prefixo + ("date-value" if data else "value"), str(valor))
        if original.hasAttributeNS(CALC, "value-type"):
            no.setAttributeNS(CALC, _prefixo(original, CALC) + "value-type", tipo)
        paragrafo = no.ownerDocument.createElementNS(P, _prefixo(original, P) + "p")
        paragrafo.appendChild(no.ownerDocument.createTextNode(valor.strftime("%d/%m/%Y") if data else str(valor)))
        no.appendChild(paragrafo)
    return no


def _linhas(no):
    for filho in _filhos(no, T, "table-row", "table-header-rows", "table-row-group", "table-rows"):
        if filho.localName == "table-row":
            yield filho
        else:
            yield from _linhas(filho)


def _ods(doc, linha, mudancas, envolvidos):
    planilha, = doc.getElementsByTagNameNS(O, "spreadsheet")
    aba, = [no for no in _filhos(planilha, T, "table") if no.getAttributeNS(T, "name") == "dados"]
    if any(no.getAttributeNS(T, "protected") in ("true", "1") for no in (aba, planilha)):
        raise ErroEdicao("A planilha está protegida.")
    numero = 1
    for registro in _linhas(aba):
        tamanho = int(registro.getAttributeNS(T, "number-rows-repeated") or 1)
        if numero <= linha < numero + tamanho:
            break
        numero += tamanho
    else:
        raise ErroEdicao("Linha não encontrada na aba dados.")

    trocas = {}
    coluna = 1
    repeticao = "number-columns-repeated"
    for celula in _filhos(registro, T, "table-cell", "covered-table-cell"):
        fim = coluna + int(celula.getAttributeNS(T, repeticao) or 1)
        if celula.hasAttributeNS(T, "formula"):
            for i in range(max(coluna, 4), min(fim, 13)):
                if i % 3:
                    _formula(i, linha)
            for i in envolvidos:
                if coluna <= i < fim and (i % 3 or not _soma_simples(
                        celula.getAttributeNS(T, "formula"), i, linha, True)):
                    _formula(i, linha)
        partes = []
        cursor = coluna
        for i in sorted(mudancas):
            if coluna <= i < fim:
                if cursor < i:
                    copia = celula.cloneNode(True)
                    _repetido(copia, repeticao, i - cursor)
                    partes.append(copia)
                nova = _valor_ods(celula, mudancas[i])
                _repetido(nova, repeticao, 1)
                partes.append(nova)
                cursor = i + 1
        if partes:
            if cursor < fim:
                copia = celula.cloneNode(True)
                _repetido(copia, repeticao, fim - cursor)
                partes.append(copia)
            trocas[celula] = partes
        coluna = fim
    if max(mudancas) >= coluna:
        raise ErroEdicao("Faltam células no bloco de férias da linha selecionada.")
    if tamanho > 1:
        if any(n.hasAttribute("xml:id") for n in [registro, *registro.getElementsByTagName("*")]):
            raise ErroEdicao("Linha repetida com identificadores XML. Edição bloqueada.")
        partes = []
        for quantidade in (linha - numero, 1, numero + tamanho - linha - 1):
            if quantidade:
                copia = registro.cloneNode(True)
                _repetido(copia, "number-rows-repeated", quantidade)
                partes.append(copia)
        alvo = partes[int(linha > numero)]
        for antigo, copia in zip(registro.childNodes, list(alvo.childNodes)):
            if antigo in trocas:
                for novo in trocas[antigo]:
                    alvo.insertBefore(novo, copia)
                alvo.removeChild(copia)
        return {registro: partes}
    return trocas


def _xlsx(origem, destino, aba, linha, mudancas, primeira):
    # openpyxl identifica a parte da aba, fórmulas, estilos de data e época.
    # Evita salvar o workbook inteiro, o que descartaria caches e objetos.
    livro = load_workbook(origem, read_only=True, data_only=False)
    try:
        folha = livro[aba]
        caminho = folha._worksheet_path
        epoca = livro.epoch
        valores = next(folha.iter_rows(min_row=linha, max_row=linha, max_col=12))
        for i, celula in enumerate(valores, 1):
            if primeira <= i <= 12 and celula.data_type == "f" and not (
                    (i - primeira) % 3 == 2 and isinstance(celula.value, str)
                    and _soma_simples(celula.value, i, linha, False)):
                _formula(i, linha)
        datas = {i for i in mudancas if is_date_format(valores[i - 1].number_format or "")}
    finally:
        livro.close()

    def editar(doc):
        if doc.getElementsByTagNameNS(X, "sheetProtection"):
            raise ErroEdicao("A aba está protegida.")
        for tipo in ("mergeCell", "f"):
            for no in doc.getElementsByTagNameNS(X, tipo):
                if no.hasAttribute("ref"):
                    a, b, c, d = range_boundaries(no.getAttribute("ref"))
                    if b <= linha <= d and any(a <= i <= c for i in mudancas):
                        raise ErroEdicao("A parcela atinge uma mesclagem ou fórmula matricial.")
        registro, = [r for r in doc.getElementsByTagNameNS(X, "row") if r.getAttribute("r") == str(linha)]
        prefixo = registro.prefix + ":" if registro.prefix else ""
        for i, valor in mudancas.items():
            ref = f"{get_column_letter(i)}{linha}"
            celulas = _filhos(registro, X, "c")
            no = next((c for c in celulas if c.getAttribute("r") == ref), None)
            if no is None:
                no = doc.createElementNS(X, prefixo + "c")
                no.setAttribute("r", ref)
                proxima = next((c for c in celulas if range_boundaries(c.getAttribute("r"))[0] > i), None)
                registro.insertBefore(no, proxima)
            for filho in list(no.childNodes):
                if filho.namespaceURI == X and filho.localName == "f":
                    if filho.hasAttribute("t") or (i - primeira) % 3 != 2 or not _soma_simples(
                            filho.firstChild.data if filho.firstChild else "", i, linha, False):
                        _formula(i, linha)
                    continue
                if filho.nodeType == no.ELEMENT_NODE and filho.localName not in ("v", "is"):
                    raise ErroEdicao("Conteúdo especial em célula da parcela. Edição bloqueada.")
                no.removeChild(filho)
            if no.hasAttribute("t"):
                no.removeAttribute("t")
            if valor is not None:
                if isinstance(valor, date) and i in datas:
                    valor = int(to_excel(valor, epoca))
                no.setAttribute("t", "d" if isinstance(valor, date) else "n")
                v = doc.createElementNS(X, prefixo + "v")
                v.appendChild(doc.createTextNode(str(valor)))
                no.appendChild(v)
        return {registro: [registro]}

    _pacote(origem, destino, caminho, editar)


def _csv(origem, destino, cfg, linha, mudancas, primeira):
    dados = origem.read_bytes()
    codec = cfg.get("codificacao_csv", "utf-8-sig")
    if codec == "utf-8-sig" and not dados.startswith(b"\xef\xbb\xbf"):
        codec = "utf-8"
    texto = dados.decode(codec)
    linhas = texto.splitlines(keepends=True)
    separador = cfg.get("delimitador_csv", ",")
    largura = 12 if primeira == 3 else 64
    if texto.encode(codec) != dados:
        raise ErroEdicao(CSV_LEITURA)
    for n, trecho in enumerate(linhas, 1):
        try:
            campos, = csv.reader([trecho], delimiter=separador, strict=True)
        except (ValueError, csv.Error):
            raise ErroEdicao(CSV_LEITURA) from None
        if len(campos) != largura or any(c.lstrip().startswith("=") for c in campos):
            raise ErroEdicao(CSV_LEITURA)
        if n == linha:
            fim = trecho[len(trecho.rstrip("\r\n")):]
            for i, valor in mudancas.items():
                campos[i - 1] = (valor.strftime("%d/%m/%Y") if isinstance(valor, date)
                                 else str(valor) if valor is not None else "")
            saida = io.StringIO(newline="")
            csv.writer(saida, delimiter=separador).writerow(campos)
            linhas[n - 1] = saida.getvalue()[:-2] + fim
    if destino is not None:
        destino.write_bytes("".join(linhas).encode(codec))


def escrever(origem, destino, config, original, previa):
    cfg, primeira = perfil(config)
    novos, antigos = blocos(previa.pessoa), blocos(original)
    mudancas = {}
    envolvidos = []
    for numero in previa.alterados:
        for j, valor in enumerate(novos[numero - 1]):
            coluna = primeira + (numero - 1) * 3 + j
            envolvidos.append(coluna)
            if valor is None or valor != antigos[numero - 1][j]:
                mudancas[coluna] = valor
    extensao = origem.suffix.lower()
    linha = original.linha
    if extensao == ".ods":
        _pacote(origem, destino, "content.xml", lambda doc: _ods(doc, linha, mudancas, envolvidos))
    elif extensao == ".xlsx":
        _xlsx(origem, destino, cfg["aba"], linha, mudancas, primeira)
    else:
        _csv(origem, destino, cfg, linha, mudancas, primeira)
