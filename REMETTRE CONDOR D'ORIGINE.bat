@echo off
chcp 65001 >nul
rem Secours sans fenêtre : enlève tous les liens d'add-ons et remet les vrais fichiers d'origine de Condor.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
echo Remise de Condor d'origine (Condor doit être fermé)...
py -3.12 moteur.py --origine
pause
