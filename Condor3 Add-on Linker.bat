@echo off
rem Condor3 Add-on Linker : choisir « Condor d'origine » ou un add-on, d'un clic.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
start "" pyw -3.12 condor3_addon_linker.pyw
