@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto error
)
".venv\Scripts\python.exe" -c "import hashlib, pathlib, sys; h = hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest(); m = pathlib.Path('.venv/mamrelia.ready'); sys.exit(0 if m.exists() and m.read_text(encoding='ascii').strip() == h else 1)" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto error
  ".venv\Scripts\python.exe" -c "import hashlib, pathlib; pathlib.Path('.venv/mamrelia.ready').write_text(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest(), encoding='ascii')" || goto error
)
".venv\Scripts\python.exe" start.py %*
if errorlevel 1 goto error
exit /b
:error
pause
exit /b 1
