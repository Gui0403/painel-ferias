"""Painel de férias para o desktop Windows."""

import csv
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from PySide6.QtCore import QDate, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .apresentacao import PERIODOS, PREFIXO_RESTANTE_NEGATIVO, preparar_painel
from .infraestrutura import AbaAusente, ColunasInvalidas, FonteTabela
from .tema import TEMA


LISTAS = (
    ("Entrando de férias", "Ninguém entra de férias neste período."),
    ("Apresentando-se de férias", "Ninguém se apresenta neste período."),
)
SITUACAO = (
    ("Ainda não tirou férias", "Nenhuma pessoa nesta situação."),
    ("Já terminou as férias", "Nenhuma pessoa nesta situação."),
)


class SeletorTabela(QComboBox):
    abrindo = Signal()

    def showPopup(self):
        self.abrindo.emit()
        super().showPopup()


class Secao(QFrame):
    def __init__(self, titulo, *, alertas=False):
        super().__init__()
        self.setObjectName("alertas" if alertas else "secao")
        self.titulo = titulo
        self.exibe_alertas = alertas
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(15, 12, 15, 12)
        self.layout.setSpacing(9)

        cabecalho = QHBoxLayout()
        cabecalho.addWidget(rotulo(titulo, "tituloSecao"), 1)
        self.contador = rotulo("0", "contador")
        self.contador.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cabecalho.addWidget(self.contador, alignment=Qt.AlignmentFlag.AlignTop)
        self.layout.addLayout(cabecalho)
        self.itens = QVBoxLayout()
        self.itens.setSpacing(7)
        self.layout.addLayout(self.itens)
        self.layout.addStretch()

    def mostrar(self, itens, vazio):
        self.contador.setText(str(len(itens)))
        self.contador.setAccessibleName(f"{self.titulo}: {len(itens)}")
        while self.itens.count():
            widget = self.itens.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()

        if not itens:
            self.itens.addWidget(rotulo(vazio, "muted"))
            return
        for indice, (titulo, *linhas) in enumerate(itens):
            if indice:
                separador = QFrame()
                separador.setObjectName("separador")
                separador.setFixedHeight(1)
                self.itens.addWidget(separador)
            registro = QWidget()
            layout = QVBoxLayout(registro)
            layout.setContentsMargins(0, 1, 0, 1)
            layout.setSpacing(3)
            layout.addWidget(rotulo(titulo, "tituloRegistro", selecionavel=True))
            for linha in linhas:
                estilo = "detalhe"
                if self.exibe_alertas:
                    if linha.startswith(PREFIXO_RESTANTE_NEGATIVO):
                        estilo = "saldoNegativo"
                    elif not linha.startswith("Linha "):
                        estilo = "atencao"
                layout.addWidget(rotulo(linha, estilo, selecionavel=True))
            self.itens.addWidget(registro)


def rotulo(texto="", estilo="", *, selecionavel=False):
    componente = QLabel(texto)
    componente.setObjectName(estilo)
    componente.setWordWrap(True)
    componente.setTextFormat(Qt.TextFormat.PlainText)
    if selecionavel:
        componente.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return componente


class PainelFerias(QMainWindow):
    def __init__(self, caminho_config=Path(__file__).resolve().parent.parent / "config.json"):
        super().__init__()
        self.fonte = FonteTabela(caminho_config)
        self.em_colunas = None

        self.setWindowTitle("Painel Diário de Férias")
        self.setMinimumSize(490, 460)
        self.setStyleSheet(TEMA)

        rolagem = QScrollArea()
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setCentralWidget(rolagem)
        corpo = QWidget()
        corpo.setObjectName("corpo")
        rolagem.setWidget(corpo)
        layout = QVBoxLayout(corpo)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(self.montar_cabecalho())

        self.intervalo = rotulo(estilo="muted")
        layout.addWidget(self.intervalo)
        self.grade = QGridLayout()
        self.grade.setSpacing(12)
        self.secoes = [Secao(titulo) for titulo, _ in LISTAS]
        layout.addLayout(self.grade)
        layout.addWidget(rotulo("Situação no ano", "tituloSecao"))
        self.grade_ano = QGridLayout()
        self.grade_ano.setSpacing(12)
        self.secoes_ano = [Secao(titulo) for titulo, _ in SITUACAO]
        layout.addLayout(self.grade_ano)
        self.alertas = Secao("Alertas da tabela", alertas=True)
        layout.addWidget(self.alertas)
        layout.addStretch()
        self.ajustar_grade(1040)
        self.resize(1040, 760)
        self.atualizar()

    def montar_cabecalho(self):
        cabecalho = QFrame()
        cabecalho.setObjectName("cabecalho")
        layout = QVBoxLayout(cabecalho)
        layout.setContentsMargins(0, 0, 0, 2)
        layout.setSpacing(8)
        linha_titulo = QHBoxLayout()
        linha_titulo.addWidget(rotulo("Painel Diário de Férias", "titulo"), 1)
        self.atalho_alertas = QPushButton()
        self.atalho_alertas.setObjectName("atalhoAlertas")
        self.atalho_alertas.setToolTip("Ir para os detalhes dos alertas")
        self.atalho_alertas.clicked.connect(self.ir_para_alertas)
        self.atalho_alertas.hide()
        linha_titulo.addWidget(self.atalho_alertas)
        layout.addLayout(linha_titulo)

        linha_fonte = QHBoxLayout()
        etiqueta = rotulo("Tabela")
        self.seletor = SeletorTabela()
        self.seletor.setAccessibleName("Tabela")
        self.seletor.setPlaceholderText("Escolha uma tabela")
        self.seletor.setMinimumContentsLength(16)
        self.seletor.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.seletor.abrindo.connect(self.sincronizar_fontes)
        self.seletor.textActivated.connect(self.selecionar_fonte)
        etiqueta.setBuddy(self.seletor)
        linha_fonte.addWidget(etiqueta)
        linha_fonte.addWidget(self.seletor, 1)
        self.horario = rotulo(estilo="muted")
        linha_fonte.addWidget(self.horario)
        layout.addLayout(linha_fonte)
        self.erro = rotulo(estilo="erro", selecionavel=True)
        self.erro.hide()
        layout.addWidget(self.erro)

        linha_data = QHBoxLayout()
        linha_data.setSpacing(6)
        self.data = QDateEdit(QDate.currentDate())
        self.data.setAccessibleName("Data selecionada")
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.data.setCalendarPopup(True)
        self.data.setDateRange(QDate(1, 1, 1), QDate(9999, 12, 31))
        self.data.dateChanged.connect(self.renderizar)
        for titulo, descricao, acao in (
            ("‹", "Dia anterior", lambda: self.deslocar(-1)),
            ("Hoje", "Ir para a data de hoje e mostrar os eventos do dia", self.ativar_hoje),
            ("›", "Dia seguinte", lambda: self.deslocar(1)),
        ):
            botao = QPushButton(titulo)
            botao.setAccessibleName(descricao)
            botao.setToolTip(descricao)
            botao.clicked.connect(acao)
            linha_data.addWidget(botao)
        linha_data.addWidget(self.data)
        self.periodo = QComboBox()
        self.periodo.setAccessibleName("Período")
        self.periodo.addItems(PERIODOS)
        self.periodo.currentTextChanged.connect(self.renderizar)
        linha_data.addWidget(self.periodo)
        linha_data.addStretch()
        layout.addLayout(linha_data)

        linha_busca = QHBoxLayout()
        self.busca = QLineEdit()
        self.busca.setMinimumWidth(95)
        self.busca.setAccessibleName("Buscar por nome")
        self.busca.setPlaceholderText("Buscar por nome")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(self.renderizar)
        linha_busca.addWidget(self.busca, 1)
        atualizar = QPushButton("Atualizar tabela")
        atualizar.setObjectName("acaoPrincipal")
        atualizar.clicked.connect(self.atualizar)
        linha_busca.addWidget(atualizar)
        layout.addLayout(linha_busca)
        return cabecalho

    def ir_para_alertas(self):
        self.centralWidget().verticalScrollBar().setValue(self.alertas.y())

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        self.ajustar_grade(evento.size().width())

    def ajustar_grade(self, largura):
        em_colunas = largura >= 1000
        if em_colunas == self.em_colunas:
            return
        self.em_colunas = em_colunas
        for grade, secoes in ((self.grade, self.secoes), (self.grade_ano, self.secoes_ano)):
            for indice, secao in enumerate(secoes):
                grade.removeWidget(secao)
                grade.addWidget(secao, 0 if em_colunas else indice, indice if em_colunas else 0)
                grade.setColumnStretch(indice, int(em_colunas or indice == 0))

    def deslocar(self, dias):
        destino = self.data.date().addDays(dias)
        if self.data.minimumDate() <= destino <= self.data.maximumDate():
            self.data.setDate(destino)

    def ativar_hoje(self):
        with QSignalBlocker(self.data), QSignalBlocker(self.periodo):
            self.data.setDate(QDate.currentDate())
            self.periodo.setCurrentIndex(0)
        self.renderizar()

    def atualizar(self):
        self.carregar_fonte()

    def selecionar_fonte(self, nome):
        if nome != self.fonte.arquivo:
            self.carregar_fonte(nome)

    def sincronizar_fontes(self):
        try:
            nomes = self.fonte.listar()
        except OSError:
            nomes = []
        atual = self.fonte.arquivo
        if atual and atual not in nomes:
            nomes.insert(0, atual)
        with QSignalBlocker(self.seletor):
            self.seletor.clear()
            self.seletor.addItems(nomes)
            self.seletor.setCurrentIndex(self.seletor.findText(atual) if atual else -1)
        self.seletor.setToolTip(atual or "Escolha uma tabela da pasta do painel.")

    def carregar_fonte(self, nome=None):
        try:
            self.fonte.carregar(nome)
        except (OSError, ValueError, TypeError, KeyError, LookupError, csv.Error,
                BadZipFile, ParseError, OverflowError) as erro:
            if isinstance(erro, AbaAusente):
                mensagem = "A tabela não tem a aba esperada. Confira o nome da aba no config.json."
            elif isinstance(erro, ColunasInvalidas):
                mensagem = "As colunas da tabela não correspondem à configuração. Confira a ordem das colunas."
            elif isinstance(erro, FileNotFoundError):
                mensagem = "Não encontrei o arquivo esperado na pasta do painel. Confira a tabela e o config.json."
            else:
                mensagem = "Não consegui carregar a tabela. Confira se o arquivo abre e se é possível ler as configurações."
            if self.fonte.pessoas is not None:
                mensagem += " Continuo mostrando a última tabela lida."
            self.erro.setText(mensagem)
            self.erro.show()
        else:
            self.erro.hide()
        ultima = self.fonte.ultima_leitura
        self.horario.setText(f"Última leitura: {ultima:%d/%m/%Y %H:%M}" if ultima else "Aguardando leitura")
        self.sincronizar_fontes()
        self.renderizar()

    def renderizar(self, *_):
        termo = self.busca.text().strip()
        pessoas = self.fonte.pessoas
        painel = preparar_painel(pessoas or [], self.data.date().toPython(), termo, self.periodo.currentText())
        self.intervalo.setText(painel.intervalo)
        for secao, (_, vazio), itens in zip(self.secoes + self.secoes_ano, LISTAS + SITUACAO,
                                           painel.movimentos + painel.situacao):
            if pessoas is None:
                vazio = "Tabela ainda não carregada."
            elif termo:
                vazio = "Nenhum resultado para esta busca."
            secao.mostrar(itens, vazio)
        vazio_alertas = "Nenhum alerta na tabela."
        if pessoas is None:
            vazio_alertas = "Tabela ainda não carregada."
        elif termo:
            vazio_alertas = "Nenhum alerta para esta busca."
        self.alertas.mostrar(painel.alertas, vazio_alertas)
        self.atalho_alertas.setText(f"Alertas ({len(painel.alertas)})")
        self.atalho_alertas.setVisible(bool(painel.alertas))
