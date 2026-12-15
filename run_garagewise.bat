@echo off
setlocal
cd /d "%~dp0"
echo ====================================================
echo  GarageWise - Local vehicle maintenance tracker
echo ====================================================
if not exist ".venv\Scripts\python.exe" (
  echo Creating a local Python environment...
  py -m venv .venv
  if errorlevel 1 (
    echo Python could not be started. Install Python from python.org.
    pause
    exit /b 1
  )
)
echo Installing or checking the Python dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependencies could not be installed. Check your Internet connection.
  pause
  exit /b 1
)
echo.
echo Open http://127.0.0.1:5000 in your web browser.
echo Press CTRL+C here to stop GarageWise.
echo.
".venv\Scripts\python.exe" app.py
pause
