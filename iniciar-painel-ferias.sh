#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

python_venv=".venv-linux/bin/python"
if [[ ! -x "$python_venv" ]] ||
    ! "$python_venv" -I -c 'import sys, openpyxl; from PySide6.QtWidgets import QApplication; sys.exit(sys.prefix == sys.base_prefix)'; then
    printf '%s\n' 'Ambiente Linux ausente ou incompleto. Execute ./preparar-ambiente.sh na pasta do projeto.' >&2
    exit 1
fi

if ! "$python_venv" -I -c 'import ctypes; ctypes.CDLL("libxcb-cursor.so.0")' 2>/dev/null; then
    printf '%s\n' 'Falta libxcb-cursor.so.0 para o Qt. No Debian/Ubuntu, execute: sudo apt install libxcb-cursor0' >&2
    exit 1
fi

exec "$python_venv" -E -s -B -m ferias
