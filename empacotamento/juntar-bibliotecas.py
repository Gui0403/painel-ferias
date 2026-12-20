"""Copia para dentro da AppImage as bibliotecas que um desktop Linux não garante.

Fica de fora só o que todo desktop já tem e que precisa ser o do próprio sistema
(glibc, driver gráfico, X11, fontconfig), seguindo a lista de exclusão do projeto AppImage.
Também remove plugins do Qt que o painel não usa e que puxariam GTK, Wayland e TLS.
Uso: python3 juntar-bibliotecas.py PASTA_DO_APP PASTA_DESTINO
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

DO_SISTEMA = re.compile(
    r"^(ld-linux|libc|libm|libdl|libpthread|librt|libresolv|libutil|libanl|libnsl|libBrokenLocale"
    r"|libstdc\+\+|libgcc_s"
    r"|libGL|libGLX|libGLdispatch|libEGL|libOpenGL|libdrm|libgbm|libvulkan"
    r"|libX11|libxcb\.so|libxcb-dri|libxcb-glx|libxcb-present|libXau|libXdmcp"
    r"|libfontconfig|libfreetype|libharfbuzz|libexpat|libz\.so|libuuid)[.-]"
)
PLUGINS_SEM_USO = ("platformthemes", "wayland-decoration-client", "wayland-graphics-integration-client",
                   "wayland-shell-integration", "tls", "networkinformation")


def remover_plugins(app):
    for pasta in app.rglob("plugins"):
        for nome in PLUGINS_SEM_USO:
            alvo = pasta / nome
            if alvo.is_dir():
                shutil.rmtree(alvo)
        plataformas = pasta / "platforms"
        if plataformas.is_dir():
            for plugin in plataformas.glob("*.so"):
                if "wayland" in plugin.name:
                    plugin.unlink()
    # Sem os plugins Wayland, a biblioteca Wayland do Qt fica sem uso (o painel usa X11 ou XWayland).
    for biblioteca in [*app.rglob("libQt6Wayland*"), *app.rglob("libQt6Wl*")]:
        biblioteca.unlink()


def dependencias(arquivo):
    saida = subprocess.run(["ldd", str(arquivo)], capture_output=True, text=True).stdout
    for linha in saida.splitlines():
        partes = linha.split("=>")
        if len(partes) == 2 and partes[1].strip().startswith("/"):
            yield partes[0].strip(), Path(partes[1].split()[0])


def main(app, destino):
    app, destino = Path(app), Path(destino)
    remover_plugins(app)
    destino.mkdir(parents=True, exist_ok=True)
    presentes = {p.name for p in app.rglob("*.so*")}
    fila = [p for p in app.rglob("*.so*") if p.is_file()]
    copiadas = []
    while fila:
        for nome, caminho in dependencias(fila.pop()):
            if nome in presentes or DO_SISTEMA.match(nome):
                continue
            copia = destino / nome
            shutil.copy2(caminho.resolve(), copia)
            presentes.add(nome)
            fila.append(copia)
            copiadas.append(nome)
    print(f"bibliotecas juntadas: {len(copiadas)}")
    for nome in sorted(copiadas):
        print("  " + nome)


if __name__ == "__main__":
    main(*sys.argv[1:3])
