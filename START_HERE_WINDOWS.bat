@echo off
setlocal
cd /d "%~dp0"

echo Starting MTU P^&ID Streamlit package from:
echo %CD%
echo.

where py >nul 2>nul
if %errorlevel%==0 (
    py -m pip install -r requirements.txt
    py -m streamlit run streamlit_app.py
) else (
    python -m pip install -r requirements.txt
    python -m streamlit run streamlit_app.py
)

pause
