#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Python 3 não encontrado. Instale Python 3.10 ou posterior pela sua distribuição.' >&2
    exit 1
fi
if ! python3 -I -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
    printf '%s\n' 'O painel precisa de Python 3.10 ou posterior.' >&2
    exit 1
fi
if ! python3 -I -c 'import venv, ensurepip' >/dev/null 2>&1 ||
    ! python3 -I -m ensurepip --version >/dev/null 2>&1; then
    versao=$(python3 -I -c 'import sys; print("%s.%s" % sys.version_info[:2])')
    printf 'Falta venv ou ensurepip. No Debian/Ubuntu, execute: sudo apt install python%s-venv\n' "$versao" >&2
    exit 1
fi

ambiente=".venv-linux"
python_venv="$ambiente/bin/python"
if [[ ! -x "$python_venv" ]]; then
    if ! python3 -I -m venv "$ambiente"; then
        printf '%s\n' 'Falha ao criar .venv-linux. Verifique a permissão da pasta e o suporte da distribuição a venv e ensurepip.' >&2
        exit 1
    fi
fi
if ! "$python_venv" -I -c 'import sys; sys.exit(sys.prefix == sys.base_prefix)'; then
    printf '%s\n' 'O .venv-linux não é um ambiente virtual válido. Renomeie essa pasta e execute novamente.' >&2
    exit 1
fi
if ! "$python_venv" -I -m pip install -r requirements.txt; then
    printf '%s\n' 'Falha ao instalar as dependências no .venv-linux. Confira o erro do pip acima.' >&2
    exit 1
fi
if ! "$python_venv" -I -c 'import openpyxl; from PySide6.QtWidgets import QApplication'; then
    printf '%s\n' 'Não foi possível importar openpyxl ou PySide6. Confira o erro acima e as bibliotecas do Qt na sua distribuição.' >&2
    exit 1
fi

printf '%s\n' 'Ambiente pronto. Execute ./iniciar-painel-ferias.sh.'
