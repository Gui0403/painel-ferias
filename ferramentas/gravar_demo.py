"""Grava o vídeo de demonstração do README a partir da interface real do painel.

O script monta uma pasta temporária só com dados fictícios, abre o painel de verdade,
percorre as telas numa ordem fixa, captura cada tela (apenas a janela, sem desktop,
cursor ou notificações) e monta MP4 e GIF com o ffmpeg.

Uso, na raiz do projeto e com o ambiente virtual preparado:

    python ferramentas/gravar_demo.py            # grava em docs/
    python ferramentas/gravar_demo.py PASTA      # grava em outra pasta

Precisa de uma sessão gráfica e do ffmpeg (no PATH ou pelo pacote imageio-ffmpeg:
`pip install imageio-ffmpeg`). Nada aqui faz parte do aplicativo.

Trava de segurança: o script só aceita a planilha de demonstração publicada
(tabela-ferias-24-pessoas.xlsx, conferida pelo SHA-256) e as planilhas geradas por
tests/ficticio.py. Ele cria a própria pasta temporária com uma marca e recusa gravar
se aparecer nela qualquer arquivo que ele não criou. Nunca aponte para planilhas reais.

Pasta fictícia usada:
- "Férias 2026.xlsx": cópia da demonstração de 24 pessoas inventadas, com um alerta
  plantado (uma 3ª parcela de 10 dias para Lara Venturi, que deixa o restante negativo).
- "Férias 2025.ods" e "Férias 2024.ods": planilhas fictícias de tests/ficticio.py.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DEMO = RAIZ / "tabela-ferias-24-pessoas.xlsx"
SHA_DEMO = "c6f35cfc8e552610930eab5dd051a7fd93c01906c428019beada49eb325fc59c"
MARCA = ".painel-ferias-demo"
FPS = 15
FADE = 6  # quadros de transição suave entre cenas
FAIXA = 46  # altura da faixa da legenda, em pixels lógicos da janela
LARGURA_JANELA = 1100
LARGURA_MP4 = 960
LARGURA_GIF = 720
FPS_GIF = 8

# Uma legenda de até 4 palavras por cena do roteiro; a cena pode ter mais de uma tomada.
LEGENDAS = {
    1: "Abre no ano recente",
    2: "Troca de ano",
    3: "Quem entra e volta",
    4: "Alertas com o nome",
    5: "Editar, salvar, desfazer",
    6: "Autor e licença",
}
# Cada tomada: (cena do roteiro, segundos).
CENAS = {
    "abertura": (1, 2.5),
    "lista": (2, 2.5),
    "outro_ano": (2, 2.5),
    "movimentos": (3, 3.0),
    "alertas": (4, 3.0),
    "editor": (5, 2.0),
    "previa": (5, 3.0),
    "salvo": (5, 2.5),
    "confirmar": (5, 2.0),
    "desfeito": (5, 2.5),
    "sobre": (6, 3.0),
}


def sha256(caminho):
    return hashlib.sha256(Path(caminho).read_bytes()).hexdigest()


def montar_pasta():
    """Cria a pasta fictícia e devolve (pasta, manifesto {nome: sha256})."""
    if sha256(DEMO) != SHA_DEMO:
        sys.exit("Trava: tabela-ferias-24-pessoas.xlsx não é a demonstração fictícia publicada. Nada foi gravado.")
    import openpyxl
    sys.path.insert(0, str(RAIZ))
    from tests.ficticio import criar_ods_ano

    pasta = Path(tempfile.mkdtemp(prefix="painel-ferias-demo-")) / "Férias"
    pasta.mkdir()
    (pasta.parent / MARCA).write_text("pasta fictícia criada por ferramentas/gravar_demo.py\n", encoding="utf-8")
    livro = openpyxl.load_workbook(DEMO)
    folha = livro["Férias"]
    linha = next(c.row for c in folha["B"] if c.value == "Lara Venturi")
    folha.cell(linha, 9, 10)
    folha.cell(linha, 10, datetime(2026, 2, 2))
    folha.cell(linha, 11, datetime(2026, 2, 12))
    livro.save(pasta / "Férias 2026.xlsx")
    for ano in (2024, 2025):
        criar_ods_ano(pasta / f"Férias {ano}.ods", ano)
    return pasta, {p.name: sha256(p) for p in pasta.iterdir()}


def conferir_pasta(pasta, manifesto):
    if not (pasta.parent / MARCA).is_file():
        sys.exit("Trava: a pasta não foi criada por este script. Nada foi gravado.")
    for item in pasta.rglob("*"):
        nome = item.relative_to(pasta).as_posix()
        if item.is_dir() or manifesto.get(nome) != sha256(item):
            sys.exit(f"Trava: item inesperado ou alterado na pasta fictícia: {nome}. Nada foi gravado.")
    if set(manifesto) != {p.name for p in pasta.iterdir()}:
        sys.exit("Trava: falta arquivo na pasta fictícia. Nada foi gravado.")


def achar_ffmpeg():
    if shutil.which("ffmpeg"):
        return shutil.which("ffmpeg")
    try:
        import imageio_ffmpeg
    except ImportError:
        sys.exit("ffmpeg não encontrado. Instale o ffmpeg ou rode: pip install imageio-ffmpeg")
    return imageio_ffmpeg.get_ffmpeg_exe()


def main(saida):
    """Monta a pasta fictícia, grava num processo filho e apaga tudo quando ele termina.

    O processo filho existe para que nenhum arquivo continue aberto (por exemplo, o cache
    do driver de vídeo) na hora de apagar a pasta temporária.
    """
    pasta, manifesto = montar_pasta()
    try:
        (pasta.parent / "manifesto.json").write_text(json.dumps(manifesto), encoding="utf-8")
        resultado = subprocess.run([sys.executable, "-B", __file__, "--filho", str(pasta), str(saida)])
    finally:
        shutil.rmtree(pasta.parent, ignore_errors=True)
    if pasta.parent.exists():
        print(f"Aviso: não consegui apagar a pasta temporária {pasta.parent}. Apague-a à mão.")
    sys.exit(resultado.returncode)


def gravar_video(pasta, manifesto, saida):
    # Perfil e preferências também ficam na pasta temporária: nada vai para o perfil do usuário.
    perfil = pasta.parent / "perfil"
    perfil.mkdir()
    os.environ["PAINEL_FERIAS_DADOS"] = str(perfil / ".painel-ferias")
    os.environ["USERPROFILE"] = os.environ["HOME"] = str(perfil)
    conferir_pasta(pasta, manifesto)
    ffmpeg = achar_ffmpeg()
    sys.path.insert(0, str(RAIZ))

    from PySide6.QtCore import QDate, QPoint, QRect, Qt, QTimer
    from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
    from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
    from ferias.__main__ import criar_aplicacao
    from ferias.dialogo import EditorFerias
    from ferias.gravacao import abrir_edicao
    from ferias.interface import PainelFerias
    from ferias.pasta import Preferencias

    app = criar_aplicacao()
    capturas = {}

    def pausa(ms=400):
        fim = time.monotonic() + ms / 1000
        while time.monotonic() < fim:
            app.processEvents()
            time.sleep(0.01)

    def quadro(nome, janela, sobre=()):
        if nome not in CENAS:  # diálogo inesperado: registra para abortar depois
            capturas[nome] = None
            return
        base = janela.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
        escala = base.devicePixelRatio()
        base.setDevicePixelRatio(1)
        pintor = QPainter(base)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        if sobre:
            pintor.fillRect(base.rect(), QColor(0, 0, 0, 110))
        origem = janela.mapToGlobal(QPoint(0, 0))
        for widget in sobre:
            imagem = widget.grab().toImage()
            imagem.setDevicePixelRatio(1)
            canto = (widget.mapToGlobal(QPoint(0, 0)) - origem) * escala
            pintor.drawImage(canto, imagem)
            pintor.setPen(QPen(QColor("#8fb39a"), 2))
            pintor.drawRect(QRect(canto, imagem.size()).adjusted(-1, -1, 0, 0))
        pintor.end()
        legenda = LEGENDAS[CENAS[nome][0]]
        faixa = int(FAIXA * escala)
        tela = QImage(base.width(), base.height() + faixa, QImage.Format.Format_RGB32)
        tela.fill(QColor("#101814"))
        pintor = QPainter(tela)
        pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        fonte = QFont(app.font())
        fonte.setPixelSize(int(22 * escala))
        fonte.setBold(True)
        pintor.setFont(fonte)
        pintor.setPen(QColor("#e8efe9"))
        pintor.drawText(QRect(0, 0, tela.width(), faixa), Qt.AlignmentFlag.AlignCenter, legenda)
        pintor.drawImage(0, faixa, base)
        pintor.end()
        capturas[nome] = tela

    def no_modal(nome, botao=None, espera=700):
        """Captura o próximo diálogo modal sobre o painel e o fecha (ou clica no botão)."""
        def agir():
            caixa = QApplication.activeModalWidget()
            if caixa is None:
                return
            quadro(nome, painel, (caixa,))
            alvo = next((b for b in caixa.findChildren(QPushButton) if b.text() == botao), None) if botao else None
            if alvo:
                alvo.click()
            else:
                caixa.accept()
        QTimer.singleShot(espera, agir)

    painel = PainelFerias(caminho_config=pasta / "config.json", preferencias=Preferencias())
    painel.resize(LARGURA_JANELA, 780)
    painel.move(40, 30)
    painel.show()
    pausa(900)
    if Path(painel.fonte.pasta).resolve() != pasta.resolve():
        sys.exit(f"Trava: o painel abriu outra pasta: {painel.fonte.pasta}. Nada foi gravado.")
    if painel.fonte.arquivo != "Férias 2026.xlsx":
        sys.exit(f"A abertura não escolheu a planilha mais recente: {painel.fonte.arquivo}")
    painel.data.setDate(QDate(2026, 12, 10))
    pausa()
    quadro("abertura", painel)

    painel.seletor.showPopup()
    pausa(600)
    quadro("lista", painel, (painel.seletor.view().window(),))
    painel.seletor.hidePopup()
    painel.selecionar_fonte("Férias 2025.ods")
    painel.data.setDate(QDate(2025, 3, 5))
    pausa()
    if painel.fonte.arquivo != "Férias 2025.ods" or len(painel.fonte.pessoas) != 5:
        sys.exit(f"A troca de ano não carregou a planilha de 2025: {painel.fonte.arquivo!r}, "
                 f"{len(painel.fonte.pessoas or [])} pessoas, erro: {painel.erro.text()!r}")
    quadro("outro_ano", painel)

    painel.selecionar_fonte("Férias 2026.xlsx")
    painel.data.setDate(QDate(2026, 12, 10))
    pausa()
    painel.periodo.setCurrentText("Nesta semana")
    painel.centralWidget().verticalScrollBar().setValue(0)
    pausa()
    quadro("movimentos", painel)
    painel.periodo.setCurrentText("Hoje")

    painel.ir_para_alertas()
    pausa()
    quadro("alertas", painel, (painel.alertas,))
    painel.centralWidget().verticalScrollBar().setValue(0)

    arquivo = pasta / "Férias 2026.xlsx"
    original = sha256(arquivo)
    pessoa = next(p for p in painel.fonte.pessoas if p.nome == "Alice Prado")
    versao, bloqueios = abrir_edicao(painel.fonte, pessoa)
    editor = EditorFerias(painel, painel.fonte, pessoa, versao, bloqueios)
    editor.show()
    pausa(600)
    quadro("editor", painel, (editor,))
    editor.campos[0].dias.setText("15")
    pausa(600)
    if not editor.gravar.isEnabled():
        sys.exit("A prévia da edição não liberou a gravação: " + editor.mensagem.text())
    quadro("previa", painel, (editor,))
    no_modal("aviso_ao_salvar", "Voltar")
    editor.salvar()
    pausa(900)
    if "aviso_ao_salvar" in capturas or not editor.backup:
        sys.exit("A edição não foi gravada.")
    painel.avisar_gravacao("Alterações salvas", editor.backup)
    editor.deleteLater()
    pausa()
    if sha256(arquivo) == original:
        sys.exit("O arquivo fictício não mudou depois de salvar.")
    quadro("salvo", painel)

    no_modal("confirmar", "Desfazer")
    painel.desfazer()
    pausa(900)
    if sha256(arquivo) != original:
        sys.exit("Desfazer não restaurou o arquivo fictício ao original.")
    quadro("desfeito", painel)
    extras = {p.name for p in pasta.iterdir()} - set(manifesto) - {"backups-ferias"}
    if extras:
        sys.exit("A pasta fictícia ganhou itens inesperados durante a gravação: " + ", ".join(sorted(extras)))

    no_modal("sobre")
    painel.sobre()
    pausa(600)
    painel.close()

    faltando = [nome for nome in CENAS if nome not in capturas]
    if faltando:
        sys.exit("Cenas não capturadas: " + ", ".join(faltando))

    quadros = pasta.parent / "quadros"
    quadros.mkdir()
    largura = LARGURA_MP4
    imagens = [capturas[n].scaledToWidth(largura, Qt.TransformationMode.SmoothTransformation) for n in CENAS]
    altura = max(i.height() for i in imagens) // 2 * 2
    faixa = round(FAIXA * largura / LARGURA_JANELA)  # altura da faixa da legenda já reduzida
    numero = 0

    def gravar(imagem):
        nonlocal numero
        tela = QImage(largura, altura, QImage.Format.Format_RGB32)
        tela.fill(QColor("#101814"))
        pintor = QPainter(tela)
        pintor.drawImage(0, 0, imagem)
        pintor.end()
        tela.save(str(quadros / f"{numero:04d}.png"))
        numero += 1

    for indice, (nome, imagem) in enumerate(zip(CENAS, imagens)):
        total = round(CENAS[nome][1] * FPS)
        parado = total - (FADE if indice < len(imagens) - 1 else 0)
        for _ in range(parado):
            gravar(imagem)
        if indice < len(imagens) - 1:
            for passo in range(1, FADE + 1):
                mistura = QImage(imagem)
                pintor = QPainter(mistura)
                pintor.setOpacity(passo / (FADE + 1))
                pintor.drawImage(0, 0, imagens[indice + 1])
                # A legenda troca de uma vez no meio da transição, sem sobrepor textos.
                pintor.setOpacity(1)
                origem = imagem if passo <= FADE // 2 else imagens[indice + 1]
                pintor.drawImage(0, 0, origem, 0, 0, largura, faixa)
                pintor.end()
                gravar(mistura)

    saida = Path(saida)
    saida.mkdir(parents=True, exist_ok=True)
    mp4, gif = saida / "demo-painel-ferias.mp4", saida / "demo-painel-ferias.gif"
    entrada = ["-framerate", str(FPS), "-i", str(quadros / "%04d.png")]
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", *entrada, "-c:v", "libx264", "-preset", "slow",
                    "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(mp4)], check=True)
    filtro = (f"fps={FPS_GIF},scale={LARGURA_GIF}:-1:flags=lanczos,split[a][b];"
              "[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=none")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", *entrada, "-vf", filtro, str(gif)], check=True)
    duracao = numero / FPS
    for arquivo_saida in (mp4, gif):
        print(f"{arquivo_saida.name}: {arquivo_saida.stat().st_size / 1e6:.2f} MB")
    print(f"MP4 {largura}x{altura}, {FPS} fps, {duracao:.1f} s, mudo. GIF {LARGURA_GIF} px, {FPS_GIF} fps.")
    print(f"SHA-256 do arquivo fictício editado e restaurado: {original}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--filho":
        pasta_filho = Path(sys.argv[2])
        manifesto_filho = json.loads((pasta_filho.parent / "manifesto.json").read_text(encoding="utf-8"))
        gravar_video(pasta_filho, manifesto_filho, sys.argv[3])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "docs")
