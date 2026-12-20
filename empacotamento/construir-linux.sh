#!/usr/bin/env bash
# Constrói a AppImage num Ubuntu 22.04 (glibc 2.35), para rodar em distribuições de 2022 em diante.
# As bibliotecas abaixo são instaladas só na máquina de build: o PyInstaller e o juntar-bibliotecas.py
# copiam para dentro do pacote tudo que o Qt usa e que um desktop Linux não garante (xcb-util,
# xkbcommon, glib, dbus...). Ficam de fora só glibc, driver gráfico, X11 e fontconfig, que todo desktop tem.
# Uso: docker run --rm -v "$PWD":/src:ro -v "$SAIDA":/saida -w /src ubuntu:22.04 bash empacotamento/construir-linux.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
SAIDA="${SAIDA:-/saida}"
B=/tmp/build
apt-get update -qq
apt-get install -y -qq --no-install-recommends python3 python3-venv python3-pip libpython3.10 binutils curl ca-certificates file \
  libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-randr0 \
  libxcb-render-util0 libxcb-image0 libxcb-xkb1 libxkbcommon-x11-0 libxkbcommon0 libegl1 libgl1 \
  libfontconfig1 libfreetype6 libdbus-1-3 libglib2.0-0 > /dev/null
python3 -m venv "$B/venv"
"$B/venv/bin/pip" install -q --disable-pip-version-check -r requirements.txt "pyinstaller>=6.11,<7"
QT_QPA_PLATFORM=offscreen "$B/venv/bin/python" -B -m unittest discover
"$B/venv/bin/pyinstaller" --noconfirm --log-level WARN --distpath "$B/dist" --workpath "$B/work" empacotamento/painel-ferias.spec
python3 empacotamento/juntar-bibliotecas.py "$B/dist/PainelFerias" "$B/dist/PainelFerias/_internal"
VERSAO=$("$B/venv/bin/python" -B -c "import ferias; print(ferias.__version__)")
mkdir -p "$B/AppDir/usr/lib" "$SAIDA"
cp -r "$B/dist/PainelFerias" "$B/AppDir/usr/lib/"
install -m 755 empacotamento/AppRun "$B/AppDir/AppRun"
cp empacotamento/painel-ferias.desktop empacotamento/painel-ferias.svg empacotamento/painel-ferias.png "$B/AppDir/"
curl -fsSL -o "$B/appimagetool" \
  https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x "$B/appimagetool"
ARCH=x86_64 "$B/appimagetool" --appimage-extract-and-run --no-appstream "$B/AppDir" \
  "$SAIDA/PainelFerias-v$VERSAO-linux.AppImage"
ls -l "$SAIDA"
