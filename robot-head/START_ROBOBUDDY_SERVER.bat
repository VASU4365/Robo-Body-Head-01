@echo off
setlocal
cd /d "%~dp0"
echo =====================================================
echo RoboBuddy AI + ESP32 voice server
echo Project: %CD%
echo =====================================================
where python >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python was not found in PATH.
  pause
  exit /b 1
)
if exist ".venv\Scripts\python.exe" (
  set "RB_PYTHON=.venv\Scripts\python.exe"
) else (
  set "RB_PYTHON=python"
)
"%RB_PYTHON%" -c "import fastapi, uvicorn; print('FastAPI/Uvicorn dependencies: OK')"
if errorlevel 1 (
  echo.
  echo Missing server dependencies. Run: python -m pip install -r requirements.txt
  pause
  exit /b 1
)
echo Starting server at http://0.0.0.0:8000
echo Keep this window open while using RoboBuddy.
echo Open dashboard: http://127.0.0.1:8000/
echo Stop server with Ctrl+C.
"%RB_PYTHON%" -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
if errorlevel 1 (
  echo.
  echo Server stopped or failed. Check the error above.
  pause
)
endlocal
