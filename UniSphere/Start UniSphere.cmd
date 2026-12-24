@echo off
setlocal
cd /d "%~dp0"
set "ENV=.venv"
if exist "..\.venv\Scripts\python.exe" if exist "..\.venv\Lib\site-packages\flask" set "ENV=..\.venv"
if not exist "%ENV%\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
py -3 -m pip --python "%ENV%" install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
set "MODE="
if "%~1"=="--local-demo" set "MODE=--local-demo"
"%ENV%\Scripts\python.exe" run.py %MODE%
if errorlevel 1 goto failed
exit /b 0
:failed
echo Could not start. Check the messages above and see README.md.
pause
exit /b 1
