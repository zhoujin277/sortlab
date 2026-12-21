@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Sort Visualizer

set PORT=8765
set MIRROR=https://pypi.tuna.tsinghua.edu.cn/simple

rem ---------- already running? ----------
curl -s --max-time 2 http://127.0.0.1:%PORT%/api/health | findstr interpreter >nul 2>nul
if not errorlevel 1 (
  echo [i] Service already running: http://127.0.0.1:%PORT%
  start "" "http://127.0.0.1:%PORT%"
  timeout /t 3 >nul
  goto end
)

rem ---------- python available? ----------
python -c "import sys" >nul 2>nul
if errorlevel 1 goto nopython

rem ---------- virtual environment ----------
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating virtual environment...
  python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" goto venvfail

rem ---------- dependencies: verify by import, not by folder ----------
".venv\Scripts\python.exe" -c "import uvicorn, fastapi" >nul 2>nul
if not errorlevel 1 goto ready

echo [2/3] Installing dependencies. Takes 1-3 minutes on first run.
echo       Keep this window open. Closing it now leaves a broken .venv.
".venv\Scripts\python.exe" -m pip install --upgrade pip -i %MIRROR% --timeout 60 --retries 2
".venv\Scripts\python.exe" -m pip install -r requirements.txt -i %MIRROR% --timeout 60 --retries 3
".venv\Scripts\python.exe" -c "import uvicorn, fastapi" >nul 2>nul
if not errorlevel 1 goto ready

echo [retry] Mirror unreachable, trying the default index...
".venv\Scripts\python.exe" -m pip install -r requirements.txt --timeout 60 --retries 3
".venv\Scripts\python.exe" -c "import uvicorn, fastapi" >nul 2>nul
if not errorlevel 1 goto ready
goto failed

:ready
echo [3/3] Starting server at http://127.0.0.1:%PORT%  (close this window to stop)
start "" "http://127.0.0.1:%PORT%"
".venv\Scripts\python.exe" -m uvicorn app.server:app --host 127.0.0.1 --port %PORT%
echo [error] Server exited unexpectedly. Read the message above.
pause
goto end

:nopython
echo [error] Python not found on PATH.
echo         Install Python 3.10+ and tick "Add Python to PATH".
echo         https://www.python.org/downloads/
pause
goto end

:venvfail
echo [error] Could not create the .venv folder.
echo         Delete .venv and run start.bat again.
pause
goto end

:failed
echo [error] Dependency install failed - usually a network problem.
echo         Try again, or run this by hand:
echo           .venv\Scripts\python.exe -m pip install -r requirements.txt
echo         Still failing? Delete the .venv folder and run start.bat again.
pause
goto end

:end
endlocal