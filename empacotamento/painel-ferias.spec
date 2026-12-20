# Spec do PyInstaller para o Painel de Férias.
# Windows: um único .exe (one-file). Linux: pasta (one-dir), empacotada depois como AppImage.
# Rode na raiz do projeto: pyinstaller --noconfirm empacotamento/painel-ferias.spec

import sys
from pathlib import Path

RAIZ = Path(SPECPATH).parent
WINDOWS = sys.platform == "win32"
NOME = "PainelFerias"

EXCLUIR = [
    "tkinter", "unittest", "pydoc", "test", "tests",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.Qt3DCore", "PySide6.QtCharts",
]

a = Analysis(
    [str(RAIZ / "painel_ferias.py")],
    pathex=[str(RAIZ)],
    datas=[(str(RAIZ / "LICENSE"), ".")],
    excludes=EXCLUIR,
    noarchive=False,
)
pyz = PYZ(a.pure)

versao = str(RAIZ / "empacotamento" / "versao-windows.txt") if WINDOWS else None

if WINDOWS:
    exe = EXE(
        pyz, a.scripts, a.binaries, a.datas, [],
        name=NOME, console=False, upx=False, version=versao,
    )
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=NOME, console=False, upx=False)
    coll = COLLECT(exe, a.binaries, a.datas, upx=False, name=NOME)
