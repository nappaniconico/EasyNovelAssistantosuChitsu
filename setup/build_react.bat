@echo off
setlocal
pushd "%~dp0.." || exit /b 1
set "UV_PROJECT_ENVIRONMENT=build\release-env"
uv sync --locked || goto failed
"build\release-env\Scripts\python.exe" setup\release.py
if errorlevel 1 goto failed
"build\release-env\Scripts\python.exe" setup\check_release.py
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
:failed
popd
exit /b 1
