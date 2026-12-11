@echo off
setlocal
cd /d "%~dp0" || goto erro_pasta
if not exist ".venv\Scripts\python.exe" goto preparar
if not exist ".venv\Scripts\pythonw.exe" goto preparar
if not exist "ferias\__main__.py" goto erro_painel

".venv\Scripts\python.exe" -I -c "import openpyxl, PySide6; from PySide6.QtWidgets import QApplication" >nul 2>&1 || goto preparar
start "" ".venv\Scripts\pythonw.exe" -E -s -B -m ferias || goto erro_painel
exit /b 0

:preparar
echo Ambiente do painel ausente ou incompleto.
echo Execute Preparar-Ambiente.cmd e depois abra este iniciador novamente.
goto falha

:erro_pasta
echo Nao foi possivel acessar a pasta do projeto.
goto falha

:erro_painel
echo Nao foi possivel iniciar o painel. Confira se a pasta ferias esta na pasta do projeto.

:falha
pause
exit /b 1
