"""Testes do painel com dados fictícios."""

import atexit
import os
import shutil
import tempfile

# Preferências dos testes numa pasta temporária, nunca no perfil real do usuário.
_DADOS = tempfile.mkdtemp(prefix="painel-ferias-testes-")
os.environ["PAINEL_FERIAS_DADOS"] = _DADOS
atexit.register(shutil.rmtree, _DADOS, ignore_errors=True)
