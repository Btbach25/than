@echo off
rem Logic is in scripts\install.ps1. This file stays plain ASCII because cmd mangles accents.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1"
if errorlevel 1 pause
