@echo off
rem Colomb en mode bureau : base SQLite, sans Docker. Ouvre le navigateur sur
rem http://127.0.0.1:8770/ . Pour fermer Colomb : menu "Quitter Colomb" dans le
rem navigateur, ou fermer cette fenetre (ou Ctrl+C).
rem Options : --port 8771 (autre port), --sans-navigateur.
setlocal
set "RACINE=%~dp0"
set "PY=%RACINE%.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Python de Colomb introuvable : "%PY%"
  echo.
  echo Installation, une seule fois, avec Python 3.12, depuis ce dossier :
  echo     py -3.12 -m venv .venv
  echo     .venv\Scripts\python -m pip install -r backend\requirements.txt
  echo.
  pause
  exit /b 1
)
title Colomb
rem Depuis backend\ : le fichier .env de Docker, a la racine, n'est pas lu.
cd /d "%RACINE%backend"
"%PY%" colomb_bureau.py %*
set "CODE=%ERRORLEVEL%"
if not "%CODE%"=="0" pause
exit /b %CODE%
