@echo off
setlocal
cd /d "%~dp0" || goto erro_pasta
set "painel_venv=.venv\Scripts\python.exe"
if not exist "requirements.txt" goto erro_requisitos

if exist "%painel_venv%" goto instalar
if exist ".venv" goto erro_ambiente

call :verificar py -3
if not defined painel_python (
    for /f "delims=" %%P in ('where python.exe 2^>nul') do (
        if not defined painel_python call :verificar "%%P"
    )
)
if not defined painel_python goto erro_python

echo Criando o ambiente virtual .venv...
%painel_python% -I -m venv ".venv" || goto erro_criacao

:instalar
echo Instalando ou atualizando as dependencias em .venv...
"%painel_venv%" -I -m pip install --upgrade -r "requirements.txt" || goto erro_pip
"%painel_venv%" -I -c "import sys, openpyxl, PySide6; from PySide6.QtWidgets import QApplication; print('Python', sys.version.split()[0]); print('openpyxl', openpyxl.__version__); print('PySide6', PySide6.__version__)" || goto erro_importacao
echo.
echo Ambiente pronto. Agora abra Iniciar-Painel-Ferias.cmd.
pause
exit /b 0

:verificar
%* -I -c "import sys, venv; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 || exit /b 1
set painel_python=%*
exit /b 0

:erro_pasta
echo Nao foi possivel acessar a pasta do projeto.
goto falha

:erro_requisitos
echo requirements.txt nao encontrado. Mantenha o arquivo ao lado deste iniciador.
goto falha

:erro_ambiente
echo A pasta .venv existe, mas o executavel do ambiente virtual esta ausente.
echo Renomeie a pasta .venv para preservar o conteudo e execute este arquivo novamente.
goto falha

:erro_python
echo Python 3.10 ou posterior nao encontrado por py -3 ou python.
echo Instale o Python para Windows e habilite o iniciador py ou o comando python.
goto falha

:erro_criacao
echo Nao foi possivel criar .venv. Confira o espaco em disco e a permissao na pasta.
goto falha

:erro_pip
echo O pip nao concluiu a instalacao. Confira a mensagem acima, a conexao e o acesso ao indice de pacotes.
echo Se o erro disser que falta o modulo pip, execute .venv\Scripts\python.exe -m ensurepip e tente novamente.
goto falha

:erro_importacao
echo As dependencias nao puderam ser carregadas. Confira a mensagem acima e execute este arquivo novamente.

:falha
pause
exit /b 1
