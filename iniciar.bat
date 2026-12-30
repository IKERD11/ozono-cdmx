@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Preparando el programa por primera vez...
  py -3 -m venv .venv || goto error
)
".venv\Scripts\python.exe" -c "import eccodes, sklearn" 2>nul || ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto error
".venv\Scripts\python.exe" programa.py %* || goto error
pause
exit /b 0
:error
echo.
echo Algo ha fallado. Revisa el mensaje de arriba y tu conexion a internet.
pause
exit /b 1
