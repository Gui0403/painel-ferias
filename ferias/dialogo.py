"""Edição local de uma única pessoa, com prévia e confirmação explícita."""

from PySide6.QtCore import QDate, QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QCalendarWidget, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from .apresentacao import PESSOA_SEM_NOME, detalhe_alerta, exibir_data, quantidade_de_dias
from .dominio import ler_data, somar_dias
from .edicao import Conflito, ErroEdicao, aviso_limpeza, calcular, pessoa_com_parcelas, prever
from .gravacao import salvar


PADROES = {
    "30 dias": ("30", "", ""),
    "15 + 15 dias": ("15", "15", ""),
    "10 + 10 + 10 dias": ("10", "10", "10"),
}
PERSONALIZADO = "Personalizado"


def texto(valor, estilo=""):
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setObjectName(estilo)
    label.setText(valor)
    return label


def confirmar(pai, titulo, mensagem, acao):
    caixa = QMessageBox(pai)
    caixa.setWindowTitle(titulo)
    caixa.setTextFormat(Qt.TextFormat.PlainText)
    caixa.setText(mensagem)
    voltar = caixa.addButton("Voltar", QMessageBox.ButtonRole.RejectRole)
    sim = caixa.addButton(acao, QMessageBox.ButtonRole.AcceptRole)
    caixa.setDefaultButton(voltar)
    caixa.setEscapeButton(voltar)
    caixa.exec()
    return caixa.clickedButton() is sim


class CamposParcela(QFrame):
    def __init__(self, numero, bloco, atualizar):
        super().__init__()
        self.setObjectName("secao")
        self.numero = numero
        grade = QGridLayout(self)
        grade.setContentsMargins(12, 6, 12, 7)
        grade.setHorizontalSpacing(9)
        grade.setVerticalSpacing(3)
        titulo = f"{numero}ª parcela"
        grade.addWidget(texto(titulo, "tituloRegistro"), 0, 0, 1, 3)
        limpar = QPushButton("Limpar parcela")
        limpar.setObjectName("discreto")
        limpar.setAccessibleName(f"Limpar {titulo}")
        limpar.clicked.connect(self.limpar)
        grade.addWidget(limpar, 0, 3, alignment=Qt.AlignmentFlag.AlignRight)
        self.dias = QLineEdit()
        self.dias.setAccessibleName(f"Dias da {titulo}")
        self.dias.setMaximumWidth(70)
        self.inicio = QLineEdit()
        self.inicio.setAccessibleName(f"Início da {titulo}")
        self.inicio.setPlaceholderText("dd/mm/aaaa")
        self.inicio.setMinimumWidth(112)
        self.inicio.setMaximumWidth(145)
        self.apresentacao = texto("—", "tituloRegistro")
        self.apresentacao.setMinimumWidth(105)
        if bloco:
            self.dias.setText(str(bloco.dias) if bloco.dias is not None else "")
            self.inicio.setText(exibir_data(bloco.inicio) if bloco.inicio else "")
            if not self.dias.text() and not self.inicio.text():
                self.dias.setText("?")
        calendario = QPushButton("Calendário")
        calendario.setAccessibleName(f"Escolher início da {titulo}")
        calendario.clicked.connect(self.escolher)
        for coluna, campo in ((0, "Dias"), (1, "Início"), (3, "Apresentação")):
            grade.addWidget(texto(campo, "muted"), 1, coluna)
        for coluna, widget in enumerate((self.dias, self.inicio, calendario, self.apresentacao)):
            grade.addWidget(widget, 2, coluna)
        grade.setColumnStretch(3, 1)
        for campo in (self.dias, self.inicio):
            campo.textChanged.connect(atualizar)

    def escolher(self):
        janela = QDialog(self)
        janela.setWindowTitle(f"Início da {self.numero}ª parcela")
        calendario = QCalendarWidget()
        calendario.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        data = ler_data(self.inicio.text())
        if data:
            calendario.setSelectedDate(QDate(data.year, data.month, data.day))
        calendario.clicked.connect(janela.accept)
        calendario.activated.connect(janela.accept)
        QVBoxLayout(janela).addWidget(calendario)
        if janela.exec():
            self.inicio.setText(calendario.selectedDate().toString("dd/MM/yyyy"))

    def limpar(self):
        self.dias.clear()
        self.inicio.clear()

    def valores(self):
        return self.dias.text(), self.inicio.text()

    def destacar_inicio(self, falta):
        if bool(self.inicio.property("pendente")) == falta:
            return
        self.inicio.setProperty("pendente", falta)
        self.inicio.setPlaceholderText("Falta a data" if falta else "dd/mm/aaaa")
        self.inicio.style().unpolish(self.inicio)
        self.inicio.style().polish(self.inicio)
        self.inicio.update()


class EditorFerias(QDialog):
    RECARREGAR = 2

    def __init__(self, pai, fonte, pessoa, versao, bloqueios):
        super().__init__(pai)
        self.setWindowTitle("Editar férias")
        self.fonte, self.pessoa, self.versao = fonte, pessoa, versao
        self.bloqueios = bloqueios
        self.backup = None
        self.nome = pessoa.nome or PESSOA_SEM_NOME
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        layout.addWidget(texto(self.nome, "tituloSecao"))
        layout.addWidget(texto(f"{fonte.arquivo}  ·  Linha {pessoa.linha}", "muted"))
        linha_tipo = QHBoxLayout()
        etiqueta = texto("Tipo de parcela")
        self.tipo = QComboBox()
        self.tipo.setAccessibleName(etiqueta.text())
        self.tipo.addItems([*PADROES, PERSONALIZADO])
        etiqueta.setBuddy(self.tipo)
        linha_tipo.addWidget(etiqueta)
        linha_tipo.addWidget(self.tipo, 1)
        layout.addLayout(linha_tipo)
        area = QScrollArea()
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidgetResizable(True)
        corpo = QWidget()
        corpo.setObjectName("corpo")
        area.setWidget(corpo)
        layout.addWidget(area, 1)
        conteudo = QVBoxLayout(corpo)
        conteudo.setContentsMargins(0, 0, 5, 0)
        conteudo.setSpacing(8)
        blocos = {p.bloco.numero: p.bloco for p in pessoa.parcelas}
        self.campos = [CamposParcela(i, blocos.get(i), self.atualizar) for i in range(1, 4)]
        dias = tuple(campo.dias.text() for campo in self.campos)
        self.tipo.setCurrentText(next((nome for nome, padrao in PADROES.items() if dias == padrao),
                                      PERSONALIZADO))
        self.tipo.currentTextChanged.connect(self.trocar_tipo)
        for campo in self.campos:
            campo.dias.textChanged.connect(lambda: self.tipo.setCurrentText(PERSONALIZADO))
            conteudo.addWidget(campo)
        conteudo.addStretch()
        self.resumo = texto("")
        layout.addWidget(self.resumo)
        self.mensagem = texto("", "atencao")
        layout.addWidget(self.mensagem)
        botoes = QHBoxLayout()
        botoes.addStretch()
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.gravar = QPushButton("Salvar alterações")
        self.gravar.setObjectName("acaoPrincipal")
        self.gravar.clicked.connect(self.salvar)
        botoes.addWidget(cancelar)
        botoes.addWidget(self.gravar)
        layout.addLayout(botoes)
        for botao in self.findChildren(QPushButton):
            botao.setAutoDefault(False)
        self.setMinimumSize(494, 420)
        self.resize(536, min(646, self.screen().availableGeometry().height() - 70))
        self.atualizar()

    def valores(self):
        return [campo.valores() for campo in self.campos]

    def trocar_tipo(self, nome):
        if nome == PERSONALIZADO:
            return
        for campo, dias in zip(self.campos, PADROES[nome]):
            with QSignalBlocker(campo.dias), QSignalBlocker(campo.inicio):
                campo.dias.setText(dias)
                if not dias:
                    campo.inicio.clear()
        self.atualizar()

    def atualizar(self):
        self.gravar.setEnabled(False)
        campos = self.valores()
        parciais = []
        for campo, (dias, inicio) in zip(self.campos, campos):
            campo.destacar_inicio(bool(dias.strip()) and not inicio.strip())
            try:
                _, _, fim = calcular(campo.numero, dias, inicio)
            except ErroEdicao:
                fim = None
            campo.apresentacao.setText(exibir_data(fim) if fim else "—")
            parciais.append((dias, inicio, fim))
        try:
            previa = prever(self.pessoa, campos)
            pessoa = previa.pessoa
            for numero in previa.alterados:
                if numero in self.bloqueios:
                    raise ErroEdicao(f"{self.bloqueios[numero]} contém uma fórmula não suportada. "
                                     "O painel não pode alterar essa parcela.")
            self.gravar.setEnabled(bool(previa.alterados))
            mensagem = "\n".join(previa.avisos)
        except ErroEdicao as erro:
            # Os dias já informados permitem conferir o saldo mesmo sem todas as datas.
            pessoa = pessoa_com_parcelas(self.pessoa, parciais)
            avisos = [str(erro)]
            avisos.extend(detalhe_alerta(pessoa, problema, (), False) for problema in pessoa.problemas
                          if problema.tipo == "restante negativo")
            for parcela in self.pessoa.parcelas:
                numero = parcela.bloco.numero
                if not any(campos[numero - 1]):
                    avisos.append(aviso_limpeza(numero))
            mensagem = "\n".join(avisos)
        soma = somar_dias(p.bloco for p in pessoa.parcelas)
        depois = pessoa.saldo_final
        desconto = self.pessoa.dispensa if self.pessoa.dispensa_informada else 0
        self.resumo.setText(
            f"Parcelas: {quantidade_de_dias(soma)}   ·   Descontos: {quantidade_de_dias(desconto)}\n"
            f"Restante antes: {quantidade_de_dias(self.pessoa.saldo_final)}   ·   Depois: {quantidade_de_dias(depois)}")
        self.mensagem.setText(mensagem)
        self.mensagem.setVisible(bool(mensagem))

    def salvar(self):
        campos = self.valores()
        try:
            previa = prever(self.pessoa, campos)
            if previa.avisos and not confirmar(
                    self, "Conferir alterações", self.nome + "\n\n" + "\n".join(previa.avisos),
                    "Salvar mesmo assim"):
                return
            self.backup = salvar(self.fonte, self.pessoa, campos, self.versao, confirmado=bool(previa.avisos))
        except Conflito as erro:
            if confirmar(self, "Tabela alterada", str(erro), "Recarregar"):
                self.done(self.RECARREGAR)
        except ErroEdicao as erro:
            self.mensagem.setText(str(erro))
            self.mensagem.show()
        else:
            self.accept()
