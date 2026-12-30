@echo off
setlocal
pushd "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Please run create_uv.bat or create_venv.bat first.
  popd
  exit /b 1
)
".venv\Scripts\python.exe" -m maintenance.kobold
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
