@echo off
title Parametrizador - Streamlit Server
cd /d "D:\parametrizador\parametrizador"
echo ===================================================
echo           INICIANDO PARAMETRIZADOR
echo ===================================================
echo Abriendo navegador en http://localhost:8501 ...
start http://localhost:8501
echo.
echo Presiona Ctrl+C en esta ventana para detener la app.
echo.
".venv\Scripts\streamlit.exe" run app.py --server.port 8501
pause
