@echo off
REM Doble clic para abrir el Parametrizador en Windows
cd /d "%~dp0"
if not exist .venv (
    echo Creando entorno virtual por primera vez...
    python -m venv .venv
    call .venv\Scripts\activate
    pip install -r requirements.txt
) else (
    call .venv\Scripts\activate
)
streamlit run app.py
pause
