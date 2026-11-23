@echo off
if exist "%~dp0python\python.exe" (
  "%~dp0python\python.exe" "%~dp0run.py" %*
) else (
  "%~dp0.venv\Scripts\python.exe" "%~dp0run.py" %*
)
exit /b %errorlevel%
