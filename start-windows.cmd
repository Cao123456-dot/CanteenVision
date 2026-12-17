@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3.12 -m venv .venv
    )
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "from importlib.metadata import version; assert all(version(name.strip().split('==')[0]) == name.strip().split('==')[1] for name in open('requirements.txt') if name.strip())" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" setup_model.py
if errorlevel 1 goto failed
echo Open http://127.0.0.1:8501 in your browser.
".venv\Scripts\python.exe" app.py --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo CanteenVision could not start. Install Python 3.12 and check the messages above.
pause
exit /b 1
