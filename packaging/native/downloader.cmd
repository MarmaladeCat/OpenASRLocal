@echo off
set "OPENLOCALASR_WHEELHOUSE=%~dp0wheels"
if exist "%~dp0python\python.exe" (
  "%~dp0python\python.exe" -m openlocalasr.entrypoints.offline_cli %*
) else (
  "%~dp0.venv\Scripts\python.exe" -m openlocalasr.entrypoints.offline_cli %*
)
exit /b %errorlevel%
