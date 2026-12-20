#!/bin/sh
# Teste de "computador novo" num contêiner sem Python e sem rede.
# Passo 1, com rede, só uma vez por imagem: instala o mínimo que todo desktop Linux já tem
# (driver gráfico OpenGL, X11, fontconfig e uma fonte). Nada do painel é instalado.
#   docker run --name base IMAGEM sh /ferias/testar-linux-limpo.sh preparar && docker commit base base-desktop
# Passo 2, sem rede: confere bibliotecas e abre o painel em modo de verificação.
#   docker run --rm --network none -v PASTA:/ferias -v RESULTADO:/resultado base-desktop sh /ferias/testar-linux-limpo.sh NOME
set -eu
if [ "$1" = preparar ]; then
  if command -v apt-get > /dev/null; then
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      libgl1 libegl1 libfontconfig1 libx11-6 libx11-xcb1 libxcb1 fonts-dejavu-core > /dev/null
  else
    dnf install -y -q mesa-libGL mesa-libEGL fontconfig libX11 libX11-xcb libxcb dejavu-sans-fonts > /dev/null
  fi
  exit 0
fi
NOME="$1"
echo "python3: $(command -v python3 || echo ausente)"
cd /ferias
APP=$(ls PainelFerias-*-linux.AppImage)
# Bibliotecas que o sistema não tem e o pacote não traz (deve ficar vazio).
rm -rf /tmp/conferir && mkdir /tmp/conferir && cd /tmp/conferir
"/ferias/$APP" --appimage-extract > /dev/null
INTERNO=$(find "$PWD/squashfs-root" -name '*.so*' -type f -exec dirname {} \; | sort -u | tr '\n' ':')
find squashfs-root -name '*.so*' -type f -exec env LD_LIBRARY_PATH="$INTERNO" ldd {} \; 2>/dev/null \
  | grep 'not found' | sort -u > "/resultado/$NOME-faltando.txt" || true
echo "bibliotecas faltando: $(wc -l < "/resultado/$NOME-faltando.txt")"
cd /ferias
"/ferias/$APP" --appimage-extract-and-run --verificar "/resultado/$NOME"
cat "/resultado/$NOME/verificacao.json"
