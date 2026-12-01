@echo off
setlocal
set "ARCH=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "ARCH=%PROCESSOR_ARCHITEW6432%"
if /i not "%ARCH%"=="AMD64" (
    echo Unsupported Windows architecture: %ARCH%. This package requires Windows x64.
    exit /b 1
)
set "PYTHON=%~dp0app\python\python.exe"
if not exist "%PYTHON%" (
    echo Missing Windows x64 runtime. Extract the entire ZIP, including app/.
    exit /b 1
)
set "PYTHONHOME="
set "PYTHONPATH="
set "OPENLOCALASR_WHEELHOUSE=%~dp0app\wheels"
"%PYTHON%" -B -s "%~dp0app\launch.py" %*
exit /b %errorlevel%
